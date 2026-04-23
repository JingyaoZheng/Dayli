"""Shared helpers for notion-client 3.x.

Notion API 2025-09-03 introduced "data sources" as the first-class entity for
querying and writing to database rows. notion-client 3.0 removed
``databases.query()`` in favor of ``data_sources.query()``, and `pages.create`
prefers ``parent={"data_source_id": ...}``.

Each database exposes one or more data sources via ``databases.retrieve()``.
The data_source_id for a given database is stable, so we cache it.
"""
from __future__ import annotations

_DS_CACHE: dict[str, str] = {}


def get_data_source_id(notion_client, database_id: str) -> str:
    """Resolve (and cache) the primary data_source_id for a database.

    Raises ``RuntimeError`` if the database has no data sources (should never
    happen for a DB created via the current Notion API).
    """
    if database_id in _DS_CACHE:
        return _DS_CACHE[database_id]
    db = notion_client.databases.retrieve(database_id=database_id)
    data_sources = db.get("data_sources") or []
    if not data_sources:
        raise RuntimeError(
            f"Notion database {database_id} has no data_sources. "
            "This can happen if the DB was created with an older API client — "
            "re-create via scripts/setup_notion.py or open the DB once in Notion UI."
        )
    ds_id = data_sources[0]["id"]
    _DS_CACHE[database_id] = ds_id
    return ds_id
