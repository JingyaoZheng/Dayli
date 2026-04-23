"""Outlook / Microsoft 365 Calendar backend (stub).

Microsoft deprecated CalDAV for Outlook.com in 2019; the only supported path is
the Graph API with OAuth 2.0. Implementing it cleanly requires:

  1. An Azure AD app registration (free Microsoft account works):
     https://portal.azure.com → App registrations → + New registration
     - Name: dayli
     - Supported account types: "Accounts in any organizational directory and personal Microsoft accounts"
     - Redirect URI: "Public client/native (mobile & desktop)" → http://localhost
  2. Grab the Application (client) ID — this is ``OUTLOOK_CLIENT_ID``
  3. Grant delegated permission ``Calendars.Read``
  4. This module would then use MSAL for device-code flow, cache the token in
     ``outlook_token.json``, and call https://graph.microsoft.com/v1.0/me/calendarView

If you want me to build this: say "add outlook for real" and tell me whether
you use a personal outlook.com account or a work/school Microsoft 365 account
(the tenant config differs).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from ..config import Config


def fetch_events(since_utc: datetime, until_utc: datetime, cfg: Config) -> list[dict[str, Any]]:
    raise NotImplementedError(
        "Outlook 日历还没接入。见 src/calendar_providers/outlook.py 顶部的说明。"
        "需要的话告诉我 'add outlook for real'，并说明你用的是个人 outlook.com 还是公司 M365 账号。"
    )
