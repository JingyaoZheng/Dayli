"""Repair Notion journal + task DBs in-place so their schemas match what the
pet expects.

Background: ``setup_notion.py`` only checks *whether* a DB exists, not its
columns. If you created the DBs manually in Notion, or deleted extra columns
at some point, both ends of the integration break silently:

  - ``write_notion_journal_entry`` POSTs Title/Date/Summary but Notion 400s
    because those properties don't exist; the tool returns is_error but the
    greeting flow logs only a single INFO line and moves on.
  - ``fetch_notion_unfinished_tasks`` runs against missing Status / Due /
    Priority columns and returns nothing useful.
  - Opening "latest journal page in Notion" 400s on the sort, because Date
    isn't a known property.

This script retrieves each DB, compares against the expected schema (from
``.env``), and uses ``databases.update`` to add missing properties. Rename
the title column if needed (e.g. the default Notion 'Name' title in the
journal DB, to match ``NOTION_JOURNAL_TITLE_PROP=Title``).

Safe to run repeatedly — a property that already exists and matches is left
untouched. No data rows are modified.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from notion_client import Client

load_dotenv(ROOT / ".env")


def _env(k: str, default: str = "") -> str:
    return os.environ.get(k, default).strip()


def _current_schema(notion: Client, db_id: str) -> tuple[str, dict]:
    """Return (data_source_id, properties) for a database.

    notion-client 3.x / API 2025-09-03: the database stub no longer carries
    property definitions — they live on each data_source. Schema mutations
    must therefore go through ``data_sources.update(...)``. ``databases.update``
    accepts a ``properties`` kwarg but silently does nothing for multi-source
    DBs, which is exactly the trap we hit the first time through.
    """
    db = notion.databases.retrieve(database_id=db_id)
    ds = db["data_sources"][0]
    ds_obj = notion.data_sources.retrieve(data_source_id=ds["id"])
    return ds["id"], ds_obj["properties"]


def _title_property_name(props: dict) -> str | None:
    for name, defn in props.items():
        if defn.get("type") == "title":
            return name
    return None


def repair_journal(notion: Client, db_id: str, title_prop: str, date_prop: str, summary_prop: str) -> None:
    print(f"Journal DB {db_id}:")
    ds_id, props = _current_schema(notion, db_id)
    existing = {name: defn["type"] for name, defn in props.items()}
    print(f"  current: {existing}")

    updates: dict[str, dict] = {}

    existing_title = _title_property_name(props)
    if existing_title is None:
        print("  [!] no title property found at all — unexpected, aborting")
        return
    if existing_title != title_prop:
        print(f"  - rename title: {existing_title!r} -> {title_prop!r}")
        updates[existing_title] = {"name": title_prop}

    if date_prop not in props:
        print(f"  - add date:    {date_prop!r}")
        updates[date_prop] = {"date": {}}
    elif props[date_prop].get("type") != "date":
        print(f"  [!] {date_prop!r} exists but is type {props[date_prop].get('type')!r} (expected date) — skipping")

    if summary_prop not in props:
        print(f"  - add text:    {summary_prop!r}")
        updates[summary_prop] = {"rich_text": {}}
    elif props[summary_prop].get("type") != "rich_text":
        print(f"  [!] {summary_prop!r} exists but is type {props[summary_prop].get('type')!r} (expected rich_text) — skipping")

    if not updates:
        print("  nothing to do")
        return

    notion.data_sources.update(data_source_id=ds_id, properties=updates)
    print(f"  ✓ applied {len(updates)} property update(s)")


def repair_tasks(
    notion: Client,
    db_id: str,
    name_prop: str,
    status_prop: str,
    due_prop: str,
    priority_prop: str,
) -> None:
    print(f"Task DB {db_id}:")
    ds_id, props = _current_schema(notion, db_id)
    existing = {name: defn["type"] for name, defn in props.items()}
    print(f"  current: {existing}")

    updates: dict[str, dict] = {}

    existing_title = _title_property_name(props)
    if existing_title is None:
        print("  [!] no title property — aborting")
        return
    if existing_title != name_prop:
        print(f"  - rename title: {existing_title!r} -> {name_prop!r}")
        updates[existing_title] = {"name": name_prop}

    if status_prop not in props:
        print(f"  - add select:  {status_prop!r} (Todo / In Progress / Done / Cancelled)")
        updates[status_prop] = {
            "select": {
                "options": [
                    {"name": "Todo", "color": "gray"},
                    {"name": "In Progress", "color": "blue"},
                    {"name": "Done", "color": "green"},
                    {"name": "Cancelled", "color": "red"},
                ]
            }
        }

    if due_prop not in props:
        print(f"  - add date:    {due_prop!r}")
        updates[due_prop] = {"date": {}}

    if priority_prop not in props:
        print(f"  - add select:  {priority_prop!r} (High / Medium / Low)")
        updates[priority_prop] = {
            "select": {
                "options": [
                    {"name": "High", "color": "red"},
                    {"name": "Medium", "color": "yellow"},
                    {"name": "Low", "color": "default"},
                ]
            }
        }

    if not updates:
        print("  nothing to do")
        return

    notion.data_sources.update(data_source_id=ds_id, properties=updates)
    print(f"  ✓ applied {len(updates)} property update(s)")


def main() -> None:
    token = _env("NOTION_TOKEN")
    journal_id = _env("NOTION_JOURNAL_DB_ID")
    task_id = _env("NOTION_TASK_DB_ID")

    if not token or not journal_id or not task_id:
        sys.exit("Need NOTION_TOKEN + NOTION_JOURNAL_DB_ID + NOTION_TASK_DB_ID in .env")

    notion = Client(auth=token)

    repair_journal(
        notion,
        journal_id,
        title_prop=_env("NOTION_JOURNAL_TITLE_PROP", "Title"),
        date_prop=_env("NOTION_JOURNAL_DATE_PROP", "Date"),
        summary_prop=_env("NOTION_JOURNAL_SUMMARY_PROP", "Summary"),
    )
    print()
    repair_tasks(
        notion,
        task_id,
        name_prop=_env("NOTION_TASK_NAME_PROP", "Name"),
        status_prop=_env("NOTION_TASK_STATUS_PROP", "Status"),
        due_prop=_env("NOTION_TASK_DUE_PROP", "Due"),
        priority_prop=_env("NOTION_TASK_PRIORITY_PROP", "Priority"),
    )


if __name__ == "__main__":
    main()
