"""Google Calendar backend (OAuth 2.0 via google-api-python-client)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from ..config import Config
from ..gauth import get_service


def fetch_events(since_utc: datetime, until_utc: datetime, cfg: Config) -> list[dict[str, Any]]:
    if not cfg.google_client_secrets_path or not cfg.google_client_secrets_path.exists():
        raise RuntimeError(
            f"GOOGLE_CLIENT_SECRETS_PATH 指向的文件不存在：{cfg.google_client_secrets_path}。"
            "见 README 的 Google Calendar OAuth 配置步骤。"
        )

    time_min = since_utc.isoformat().replace("+00:00", "Z")
    time_max = until_utc.isoformat().replace("+00:00", "Z")

    service = get_service()
    resp = (
        service.events()
        .list(
            calendarId="primary",
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=True,
            orderBy="startTime",
            maxResults=50,
        )
        .execute()
    )

    out: list[dict[str, Any]] = []
    for e in resp.get("items", []):
        start = e.get("start", {})
        end = e.get("end", {})
        out.append({
            "title": e.get("summary", "(无标题)"),
            "start": start.get("dateTime") or start.get("date"),
            "end": end.get("dateTime") or end.get("date"),
            "location": e.get("location"),
            "attendees": [a.get("email") for a in e.get("attendees", []) if a.get("email")],
            "url": e.get("htmlLink"),
        })
    return out
