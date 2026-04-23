"""One-shot Notion setup: auto-create Journal DB + Task DB with correct schema.

Prerequisites (do these in Notion UI first, ~30 seconds):
  1. Create a blank page in Notion (title e.g. "Dayli"). Anywhere in
     your workspace is fine.
  2. On that page: `...` → Connections → Add `dayli` (your integration).

Then run this script. It will:
  - Find the page(s) your integration has access to.
  - Create the two databases inside with the schema the agent expects.
  - Print the DB IDs — paste them into .env.

Usage:
    python scripts/setup_notion.py              # auto-discover parent page
    python scripts/setup_notion.py <page_id>    # specify parent explicitly
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from notion_client import Client
from notion_client.errors import APIResponseError

# Deliberately NOT calling src.config.load_config() — that function requires
# NOTION_JOURNAL_DB_ID / NOTION_TASK_DB_ID, and this script's whole point is to
# fill those two. Read the env directly instead.
load_dotenv(ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def find_parent_page(notion: Client, explicit_id: str | None) -> tuple[str, str]:
    """Return (page_id, page_title)."""
    if explicit_id:
        try:
            page = notion.pages.retrieve(explicit_id)
            title = _extract_title(page)
            return page["id"], title
        except APIResponseError as e:
            sys.exit(f"无法访问页面 {explicit_id}: {e}。确认你把 integration 分享给了这个页面。")

    # Auto-discover: search for all pages the integration can see
    resp = notion.search(filter={"property": "object", "value": "page"})
    pages = [r for r in resp.get("results", []) if r.get("object") == "page"]

    if not pages:
        sys.exit(
            "找不到任何 integration 能访问的页面。\n\n"
            "请先：\n"
            "  1. 在 Notion 里建一个空页面（比如叫 'Dayli'）\n"
            "  2. 打开那个页面 → 右上 `...` → Connections → + Add connections → 搜 `dayli` → 添加\n"
            "  3. 再跑一次这个脚本"
        )

    if len(pages) == 1:
        p = pages[0]
        return p["id"], _extract_title(p)

    # Multiple pages — let user pick
    print("Integration 有访问权限的页面多于 1 个：\n")
    for i, p in enumerate(pages):
        print(f"  [{i}] {_extract_title(p)}  ({p['id']})")
    print()
    try:
        idx = int(input("选哪一个作为 parent（输数字）？").strip())
    except (ValueError, KeyboardInterrupt):
        sys.exit("取消。")
    if idx < 0 or idx >= len(pages):
        sys.exit("编号超出范围。")
    p = pages[idx]
    return p["id"], _extract_title(p)


def _extract_title(page: dict) -> str:
    props = page.get("properties", {}) or {}
    for prop in props.values():
        if prop.get("type") == "title":
            texts = prop.get("title", []) or []
            if texts:
                return "".join(t.get("plain_text", "") for t in texts)
    return "(无标题)"


def ensure_db_exists(notion: Client, env_var: str, cfg_value: str) -> bool:
    """Check if a DB ID from .env still resolves to an accessible DB."""
    if not cfg_value:
        return False
    try:
        notion.databases.retrieve(cfg_value)
        return True
    except APIResponseError:
        return False


def create_journal_db(notion: Client, parent_page_id: str) -> str:
    resp = notion.databases.create(
        parent={"type": "page_id", "page_id": parent_page_id},
        title=[{"type": "text", "text": {"content": "每日日志 (Journal)"}}],
        properties={
            "Title": {"title": {}},
            "Date": {"date": {}},
            "Summary": {"rich_text": {}},
        },
    )
    return resp["id"]


def create_task_db(notion: Client, parent_page_id: str) -> str:
    resp = notion.databases.create(
        parent={"type": "page_id", "page_id": parent_page_id},
        title=[{"type": "text", "text": {"content": "任务 (Tasks)"}}],
        properties={
            "Name": {"title": {}},
            "Status": {
                "select": {
                    "options": [
                        {"name": "Todo", "color": "gray"},
                        {"name": "In Progress", "color": "blue"},
                        {"name": "Done", "color": "green"},
                        {"name": "Cancelled", "color": "red"},
                    ]
                }
            },
            "Due": {"date": {}},
            "Priority": {
                "select": {
                    "options": [
                        {"name": "High", "color": "red"},
                        {"name": "Medium", "color": "yellow"},
                        {"name": "Low", "color": "default"},
                    ]
                }
            },
        },
    )
    return resp["id"]


def update_env_file(env_path: Path, updates: dict[str, str]) -> bool:
    """Rewrite .env with given key=value updates. Backup original to .env.bak.

    Returns True on success, False if .env doesn't exist.
    """
    if not env_path.exists():
        return False

    backup = env_path.with_suffix(env_path.suffix + ".bak")
    backup.write_text(env_path.read_text(encoding="utf-8"), encoding="utf-8")

    lines = env_path.read_text(encoding="utf-8").splitlines()
    keys_seen: set[str] = set()
    out: list[str] = []

    for line in lines:
        stripped = line.lstrip()
        # Preserve comments + blanks exactly
        if not stripped or stripped.startswith("#"):
            out.append(line)
            continue
        if "=" not in stripped:
            out.append(line)
            continue

        key = stripped.split("=", 1)[0].strip()
        if key in updates:
            out.append(f"{key}={updates[key]}")
            keys_seen.add(key)
        else:
            out.append(line)

    # Append any keys that weren't already in the file
    for key, value in updates.items():
        if key not in keys_seen:
            out.append(f"{key}={value}")

    env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return True


def main() -> None:
    token = _env("NOTION_TOKEN")
    if not token:
        sys.exit(
            "错误：.env 里 NOTION_TOKEN 为空。\n"
            "先填 NOTION_TOKEN（<https://www.notion.so/profile/integrations>）再跑这个脚本。"
        )
    notion = Client(auth=token)

    explicit = sys.argv[1] if len(sys.argv) > 1 else None
    page_id, page_title = find_parent_page(notion, explicit)
    print(f"Parent page: {page_title}  ({page_id})\n")

    # Journal DB — if env already has an ID and it's still accessible, reuse it.
    existing_journal = _env("NOTION_JOURNAL_DB_ID")
    if ensure_db_exists(notion, "NOTION_JOURNAL_DB_ID", existing_journal):
        journal_id = existing_journal
        print(f"✓ Journal DB 已存在且可访问，跳过创建：{journal_id}")
    else:
        journal_id = create_journal_db(notion, page_id)
        print(f"✓ Journal DB 已创建：{journal_id}")

    # Task DB
    existing_task = _env("NOTION_TASK_DB_ID")
    if ensure_db_exists(notion, "NOTION_TASK_DB_ID", existing_task):
        task_id = existing_task
        print(f"✓ Task DB 已存在且可访问，跳过创建：{task_id}")
    else:
        task_id = create_task_db(notion, page_id)
        print(f"✓ Task DB 已创建：{task_id}")

    # Clean hyphens (Notion returns UUIDs with dashes; .env typically stores without)
    journal_clean = journal_id.replace("-", "")
    task_clean = task_id.replace("-", "")

    print()
    env_path = ROOT / ".env"
    updated = update_env_file(env_path, {
        "NOTION_JOURNAL_DB_ID": journal_clean,
        "NOTION_TASK_DB_ID": task_clean,
    })

    if updated:
        print(f"✓ 已自动写入 {env_path}（原文件备份到 .env.bak）")
        print(f"    NOTION_JOURNAL_DB_ID={journal_clean}")
        print(f"    NOTION_TASK_DB_ID={task_clean}")
    else:
        print("⚠ .env 文件未找到，手动把以下两行填进去：")
        print(f"    NOTION_JOURNAL_DB_ID={journal_clean}")
        print(f"    NOTION_TASK_DB_ID={task_clean}")

    print()
    print("完成。说明：")
    print("  - 新 DB 继承 parent page 的 integration 权限，不用再单独 share。")
    print("  - 列名（Title/Date/Summary、Name/Status/Due/Priority）跟 .env 默认值对上，无需改 NOTION_*_PROP。")


if __name__ == "__main__":
    main()
