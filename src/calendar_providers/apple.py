"""Apple iCloud Calendar backend (CalDAV).

Setup (one-time, in your Apple account):
  1. Enable 2FA on your Apple ID: https://appleid.apple.com/account/manage → Sign-In and Security
  2. Go to "App-Specific Passwords" → Generate; label it "dayli"
  3. Copy the 16-char password ``xxxx-xxxx-xxxx-xxxx`` into ``.env`` as ``APPLE_APP_PASSWORD``
  4. Your Apple ID email goes into ``APPLE_ID``

iCloud CalDAV endpoint: https://caldav.icloud.com
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from ..config import Config

CALDAV_URL = "https://caldav.icloud.com"


def _get_icalendar_prop(event, prop_name: str) -> str | None:
    """Safely pull a plain string from an icalendar vobject property."""
    val = event.get(prop_name)
    if val is None:
        return None
    try:
        return str(val)
    except Exception:
        return None


def fetch_events(since_utc: datetime, until_utc: datetime, cfg: Config) -> list[dict[str, Any]]:
    if not cfg.apple_id or not cfg.apple_app_password:
        raise RuntimeError(
            "Apple Calendar 需要在 .env 里填 APPLE_ID 和 APPLE_APP_PASSWORD（app-specific password）。"
            "在 appleid.apple.com → App-Specific Passwords 生成。"
        )

    try:
        import caldav
    except ImportError as e:
        raise RuntimeError("pip install caldav — 选 Apple Calendar 时需要这个依赖") from e

    client = caldav.DAVClient(
        url=CALDAV_URL,
        username=cfg.apple_id,
        password=cfg.apple_app_password,
    )
    principal = client.principal()
    calendars = principal.calendars()

    # Filter to one calendar by name if user specified
    if cfg.apple_calendar_name:
        calendars = [c for c in calendars if str(c.name or "").strip() == cfg.apple_calendar_name.strip()]
        if not calendars:
            raise RuntimeError(
                f"找不到名为 {cfg.apple_calendar_name!r} 的 iCloud 日历。"
                f"可用日历：{[str(c.name) for c in principal.calendars()]}"
            )

    out: list[dict[str, Any]] = []
    for cal in calendars:
        try:
            results = cal.date_search(start=since_utc, end=until_utc, expand=True)
        except Exception as e:
            # Some subscribed/readonly calendars may not support search — skip silently
            continue

        for item in results:
            try:
                vcal = item.icalendar_instance
                for component in vcal.walk("vevent"):
                    start = component.get("dtstart")
                    end = component.get("dtend")
                    title = _get_icalendar_prop(component, "summary") or "(无标题)"
                    location = _get_icalendar_prop(component, "location")

                    attendees_raw = component.get("attendee")
                    attendees: list[str] = []
                    if attendees_raw:
                        items_list = attendees_raw if isinstance(attendees_raw, list) else [attendees_raw]
                        for a in items_list:
                            s = str(a)
                            if s.lower().startswith("mailto:"):
                                attendees.append(s[7:])
                            else:
                                attendees.append(s)

                    start_iso = start.dt.isoformat() if start and hasattr(start, "dt") else None
                    end_iso = end.dt.isoformat() if end and hasattr(end, "dt") else None

                    out.append({
                        "title": title,
                        "start": start_iso,
                        "end": end_iso,
                        "location": location,
                        "attendees": attendees,
                        "url": None,
                        "calendar": str(cal.name or ""),
                    })
            except Exception:
                continue

    out.sort(key=lambda x: x.get("start") or "")
    return out
