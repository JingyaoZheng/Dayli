"""Read-only fetch tools backing the daily summary.

Each tool catches exceptions and returns `is_error=True` so the agent loop
stays alive when a single data source misbehaves — the LLM gets told to
write a ⚠️ line and move on.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from claude_agent_sdk import ToolAnnotations, tool
from github import Auth, Github
from github.GithubException import GithubException
from notion_client import Client as NotionClient
from pyzotero import zotero

from .calendar_providers import get_provider as _get_calendar_provider
from .config import load_config

_READ_ONLY = ToolAnnotations(readOnlyHint=True)


def _ok(payload: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2, default=str)}]}


def _err(msg: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": msg}], "is_error": True}


# -------- GitHub --------
@tool(
    "fetch_github_activity",
    "Fetch the authenticated user's GitHub activity (commits, PRs, issues) within a UTC time window. "
    "Works for private repos (requires PAT 'repo' scope). Iterates repos sorted by pushed_at, "
    "collecting commits authored by the user, PRs opened/updated by the user, and issues created by the user.",
    {"since_iso": str, "until_iso": str, "include_prs": bool, "include_issues": bool},
    annotations=_READ_ONLY,
)
async def fetch_github_activity(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        since = datetime.fromisoformat(args["since_iso"].replace("Z", "+00:00"))
        until = datetime.fromisoformat(args["until_iso"].replace("Z", "+00:00"))

        include_prs = args.get("include_prs", True)
        include_issues = args.get("include_issues", True)

        gh = Github(auth=Auth.Token(cfg.github_token), per_page=100)
        user = gh.get_user()
        login = user.login

        commits_out: list[dict[str, Any]] = []
        prs_out: list[dict[str, Any]] = []
        issues_out: list[dict[str, Any]] = []
        repos_scanned = 0

        for repo in user.get_repos(sort="pushed", direction="desc", affiliation="owner,collaborator,organization_member"):
            # Early termination: once we hit a repo whose last push is older than our window, stop.
            if repo.pushed_at is not None and repo.pushed_at < since:
                break
            repos_scanned += 1

            try:
                for commit in repo.get_commits(author=login, since=since, until=until):
                    commit_dt = commit.commit.author.date
                    if commit_dt < since or commit_dt > until:
                        continue
                    msg = (commit.commit.message or "").splitlines()[0]
                    commits_out.append({
                        "repo": repo.full_name,
                        "sha": commit.sha[:7],
                        "title": msg,
                        "url": commit.html_url,
                        "at": commit_dt.isoformat(),
                    })
            except GithubException:
                pass

            if include_prs:
                try:
                    for pr in repo.get_pulls(state="all", sort="updated", direction="desc"):
                        if pr.updated_at is None or pr.updated_at < since:
                            break
                        if pr.updated_at > until:
                            continue
                        if pr.user is None or pr.user.login != login:
                            continue
                        prs_out.append({
                            "repo": repo.full_name,
                            "title": pr.title,
                            "state": "merged" if pr.merged else pr.state,
                            "url": pr.html_url,
                            "at": pr.updated_at.isoformat(),
                        })
                except GithubException:
                    pass

            if include_issues:
                try:
                    for issue in repo.get_issues(state="all", creator=login, sort="updated", direction="desc"):
                        # The issues endpoint also returns PRs — filter them out.
                        if issue.pull_request is not None:
                            continue
                        if issue.updated_at is None or issue.updated_at < since:
                            break
                        if issue.updated_at > until:
                            continue
                        issues_out.append({
                            "repo": repo.full_name,
                            "title": issue.title,
                            "state": issue.state,
                            "url": issue.html_url,
                            "at": issue.updated_at.isoformat(),
                        })
                except GithubException:
                    pass

        gh.close()
        return _ok({
            "repos_scanned": repos_scanned,
            "commits": {"count": len(commits_out), "items": commits_out},
            "pull_requests": {"count": len(prs_out), "items": prs_out},
            "issues": {"count": len(issues_out), "items": issues_out},
        })
    except GithubException as e:
        return _err(f"GitHub API error: {e.status} {e.data}")
    except Exception as e:
        return _err(f"fetch_github_activity failed: {e}")


# -------- Zotero --------
@tool(
    "fetch_zotero_recent",
    "Fetch recent items from the user's Zotero library added within a UTC time window. "
    "Returns a JSON list with title, creators, url, date_added, abstract.",
    {"since_iso": str, "until_iso": str, "limit": int},
    annotations=_READ_ONLY,
)
async def fetch_zotero_recent(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        since = datetime.fromisoformat(args["since_iso"].replace("Z", "+00:00"))
        until = datetime.fromisoformat(args["until_iso"].replace("Z", "+00:00"))
        limit = int(args.get("limit", 30))

        zot = zotero.Zotero(cfg.zotero_user_id, "user", cfg.zotero_api_key)
        items = zot.top(limit=limit, sort="dateAdded", direction="desc")

        filtered: list[dict[str, Any]] = []
        for item in items:
            data = item.get("data", {})
            date_added_str = data.get("dateAdded")
            if not date_added_str:
                continue
            try:
                added = datetime.fromisoformat(date_added_str.replace("Z", "+00:00"))
            except ValueError:
                continue
            if added < since:
                break
            if added > until:
                continue

            creators = data.get("creators", []) or []
            creator_names = [
                (c.get("name") or f"{c.get('firstName','')} {c.get('lastName','')}").strip()
                for c in creators
            ]

            filtered.append({
                "key": data.get("key"),
                "title": data.get("title", ""),
                "item_type": data.get("itemType", ""),
                "creators": [n for n in creator_names if n],
                "url": data.get("url") or f"https://www.zotero.org/users/{cfg.zotero_user_id}/items/{data.get('key','')}",
                "date_added": date_added_str,
                "abstract": (data.get("abstractNote", "") or "")[:500],
                "tags": [t.get("tag") for t in data.get("tags", []) if t.get("tag")],
            })

        return _ok({"count": len(filtered), "items": filtered})
    except Exception as e:
        return _err(f"fetch_zotero_recent failed: {e}")


# -------- Notion tasks --------
def _notion_read_text(rich_text_list: list[dict[str, Any]] | None) -> str:
    return "".join(rt.get("plain_text", "") for rt in (rich_text_list or []))


def _notion_read_select(prop: dict[str, Any]) -> str | None:
    if not prop:
        return None
    t = prop.get("type")
    if t == "status":
        v = prop.get("status") or {}
        return v.get("name")
    if t == "select":
        v = prop.get("select") or {}
        return v.get("name")
    return None


def _notion_read_date(prop: dict[str, Any]) -> str | None:
    if not prop or prop.get("type") != "date":
        return None
    v = prop.get("date") or {}
    return v.get("start")


def _notion_read_title(prop: dict[str, Any]) -> str:
    if not prop or prop.get("type") != "title":
        return ""
    return _notion_read_text(prop.get("title"))


@tool(
    "fetch_notion_unfinished_tasks",
    "Query the Notion task database for entries whose Status is not in the excluded list. "
    "Returns id, title, status, due, priority, url for each task.",
    {
        "type": "object",
        "properties": {
            "status_not_in": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Status values to exclude (default Done, Cancelled)",
            }
        },
        "required": [],
    },
    annotations=_READ_ONLY,
)
async def fetch_notion_unfinished_tasks(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        excluded = args.get("status_not_in") or ["Done", "Cancelled"]
        notion = NotionClient(auth=cfg.notion_token)

        from .notion_helpers import get_data_source_id
        ds_id = get_data_source_id(notion, cfg.notion_task_db_id)

        results: list[dict[str, Any]] = []
        cursor: str | None = None
        while True:
            kwargs: dict[str, Any] = {"data_source_id": ds_id, "page_size": 100}
            if cursor:
                kwargs["start_cursor"] = cursor
            resp = notion.data_sources.query(**kwargs)

            for page in resp.get("results", []):
                props = page.get("properties", {})
                status = _notion_read_select(props.get(cfg.notion_task_status_prop, {}))
                if status in excluded:
                    continue
                results.append({
                    "id": page.get("id"),
                    "title": _notion_read_title(props.get(cfg.notion_task_name_prop, {})),
                    "status": status,
                    "due": _notion_read_date(props.get(cfg.notion_task_due_prop, {})),
                    "priority": _notion_read_select(props.get(cfg.notion_task_priority_prop, {})),
                    "url": page.get("url"),
                })

            if not resp.get("has_more"):
                break
            cursor = resp.get("next_cursor")

        priority_order = {"High": 0, "Medium": 1, "Low": 2, None: 3}
        results.sort(key=lambda t: (
            priority_order.get(t.get("priority"), 3),
            t.get("due") or "9999-12-31",
        ))

        return _ok({"count": len(results), "tasks": results})
    except Exception as e:
        return _err(f"fetch_notion_unfinished_tasks failed: {e}")


# -------- Notion edits (pages changed in a window) --------
def _extract_plain_title(page: dict[str, Any]) -> str:
    props = page.get("properties") or {}
    for prop in props.values():
        if prop.get("type") == "title":
            return _notion_read_text(prop.get("title")) or "(untitled)"
    return "(untitled)"


def _fetch_block_snippet(notion: NotionClient, page_id: str, max_chars: int) -> str:
    """Pull the opening few blocks as plain text.

    Only the shallow level — we don't recurse into toggle children or nested
    pages. 10 blocks is enough to get a paragraph or two for a snippet.
    """
    try:
        blocks = notion.blocks.children.list(block_id=page_id, page_size=10)
    except Exception:
        return ""
    lines: list[str] = []
    for b in blocks.get("results") or []:
        btype = b.get("type")
        data = b.get(btype) or {}
        rts = data.get("rich_text") or []
        text = "".join(rt.get("plain_text", "") for rt in rts).strip()
        if not text:
            continue
        lines.append(text)
        if sum(len(x) for x in lines) >= max_chars:
            break
    snippet = " | ".join(lines)
    if len(snippet) > max_chars:
        snippet = snippet[:max_chars].rstrip() + "…"
    return snippet


@tool(
    "fetch_notion_edits",
    "Query all Notion pages the integration can access that were edited within a UTC time "
    "window. Uses the search API sorted by last_edited_time descending. For each page returns "
    "title, url, last_edited, kind (journal / task / page — inferred from parent DB id against "
    "the configured journal + task DBs) and a short text snippet built from the opening blocks. "
    "This is how the agent learns what the user wrote or changed in Notion on a given day, "
    "separate from the unfinished-tasks query.",
    {"since_iso": str, "until_iso": str, "max_snippet_chars": int},
    annotations=_READ_ONLY,
)
async def fetch_notion_edits(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        since = datetime.fromisoformat(args["since_iso"].replace("Z", "+00:00"))
        until = datetime.fromisoformat(args["until_iso"].replace("Z", "+00:00"))
        max_snippet = int(args.get("max_snippet_chars", 400))

        notion = NotionClient(auth=cfg.notion_token)

        from .notion_helpers import get_data_source_id
        journal_ds = get_data_source_id(notion, cfg.notion_journal_db_id)
        task_ds = get_data_source_id(notion, cfg.notion_task_db_id)

        def _norm(uid: str | None) -> str:
            return (uid or "").replace("-", "").lower()

        journal_db_norm = _norm(cfg.notion_journal_db_id)
        task_db_norm = _norm(cfg.notion_task_db_id)
        journal_ds_norm = _norm(journal_ds)
        task_ds_norm = _norm(task_ds)

        edits: list[dict[str, Any]] = []
        cursor: str | None = None
        stop = False

        while not stop:
            kwargs: dict[str, Any] = {
                "filter": {"property": "object", "value": "page"},
                "sort": {"direction": "descending", "timestamp": "last_edited_time"},
                "page_size": 100,
            }
            if cursor:
                kwargs["start_cursor"] = cursor
            resp = notion.search(**kwargs)

            for page in resp.get("results") or []:
                last_edit_str = page.get("last_edited_time")
                if not last_edit_str:
                    continue
                last_edit = datetime.fromisoformat(last_edit_str.replace("Z", "+00:00"))
                # Results are sorted newest-first, so once we cross ``since`` we
                # can stop paginating entirely.
                if last_edit < since:
                    stop = True
                    break
                if last_edit > until:
                    continue

                parent = page.get("parent") or {}
                ptype = parent.get("type")
                parent_norm = _norm(
                    parent.get("database_id") or parent.get("data_source_id")
                )
                kind = "page"
                if ptype in ("database_id", "data_source_id"):
                    if parent_norm in (journal_db_norm, journal_ds_norm):
                        kind = "journal"
                    elif parent_norm in (task_db_norm, task_ds_norm):
                        kind = "task"

                edits.append({
                    "id": page.get("id"),
                    "title": _extract_plain_title(page),
                    "kind": kind,
                    "url": page.get("url"),
                    "last_edited": last_edit_str,
                    "snippet": _fetch_block_snippet(notion, page["id"], max_snippet),
                })

            if not resp.get("has_more"):
                break
            cursor = resp.get("next_cursor")

        return _ok({"count": len(edits), "edits": edits})
    except Exception as e:
        return _err(f"fetch_notion_edits failed: {e}")


# -------- Calendar (Google / Apple / Outlook via dispatcher) --------
@tool(
    "fetch_calendar_tomorrow",
    "Fetch the user's calendar events for a specific local date (YYYY-MM-DD). "
    "Works with Google / Apple iCloud / Outlook depending on CALENDAR_PROVIDER. "
    "Returns title, start, end, location, attendees.",
    {"date_iso": str},
    annotations=_READ_ONLY,
)
async def fetch_calendar_tomorrow(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        if cfg.calendar_provider == "none":
            return _ok({
                "date": args["date_iso"],
                "count": 0,
                "events": [],
                "note": "CALENDAR_PROVIDER=none — calendar disabled by user",
            })

        provider = _get_calendar_provider(cfg.calendar_provider)
        if provider is None:
            return _ok({
                "date": args["date_iso"],
                "count": 0,
                "events": [],
                "note": "no calendar provider",
            })

        local_start = datetime.fromisoformat(args["date_iso"]).replace(tzinfo=cfg.timezone)
        local_end = local_start + timedelta(days=1)
        since_utc = local_start.astimezone(ZoneInfo("UTC"))
        until_utc = local_end.astimezone(ZoneInfo("UTC"))

        events = provider.fetch_events(since_utc, until_utc, cfg)
        return _ok({
            "date": args["date_iso"],
            "provider": cfg.calendar_provider,
            "count": len(events),
            "events": events,
        })
    except Exception as e:
        return _err(f"fetch_calendar_tomorrow failed: {e}")
