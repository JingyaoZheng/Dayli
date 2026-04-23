"""Environment loading, validation, timezone helpers.

Fails loud at import time if required variables are missing — better a
non-zero exit than a half-composed journal entry.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _require(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required env var: {name}. See .env.example.")
    return value


def _optional(name: str, default: str) -> str:
    return os.environ.get(name, default).strip() or default


def _optional_opt(name: str) -> str | None:
    v = os.environ.get(name, "").strip()
    return v or None


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Config:
    # Claude
    anthropic_api_key: str
    claude_model: str

    # Locale
    timezone: ZoneInfo

    # GitHub / Zotero
    github_token: str
    zotero_user_id: str
    zotero_api_key: str

    # Notion
    notion_token: str
    notion_journal_db_id: str
    notion_task_db_id: str
    notion_journal_title_prop: str
    notion_journal_date_prop: str
    notion_journal_summary_prop: str
    notion_task_name_prop: str
    notion_task_status_prop: str
    notion_task_due_prop: str
    notion_task_priority_prop: str

    # Calendar (provider-agnostic dispatcher)
    calendar_provider: str            # "google" | "apple" | "outlook" | "none"

    # Google Calendar (only required if calendar_provider == "google")
    google_client_secrets_path: Path | None
    google_token_cache_path: Path | None

    # Apple iCloud (only required if calendar_provider == "apple")
    apple_id: str | None
    apple_app_password: str | None
    apple_calendar_name: str | None   # optional; empty = all calendars

    # Outlook (stub — not yet implemented)
    outlook_client_id: str | None
    outlook_tenant_id: str | None

    # Email (optional — only required if pet_enable_email is True)
    gmail_address: str | None
    gmail_app_password: str | None
    email_to: str | None

    # Pet
    pet_name: str
    pet_language: str                 # "zh" | "en"
    pet_enable_email: bool
    pet_sprite: Path
    pet_sprite_fallback: Path
    pet_tray_icon: Path
    pet_size: int                     # sprite side length in px; window sizes follow
    pet_greeting_time: str            # "HH:MM" local time; greeting fires at/after this, first-launch-after-target fallback

    # Chat history sources
    claude_code_projects_dir: Path
    chatgpt_export_dir: Path
    claude_ai_export_dir: Path

    # Root
    project_root: Path

    @property
    def logs_dir(self) -> Path:
        return self.project_root / "logs"

    @property
    def state_path(self) -> Path:
        return self.project_root / "state.json"

    @property
    def persona_path(self) -> Path:
        return self.project_root / "prompts" / "persona.md"

    @property
    def log_file(self) -> Path:
        return self.logs_dir / "pet.log"

    def local_now(self) -> datetime:
        return datetime.now(self.timezone)

    def window_for_date(self, date_iso: str) -> tuple[str, str]:
        """Return (since_utc_iso, until_utc_iso) spanning local 00:00-23:59:59 on date_iso."""
        local_start = datetime.fromisoformat(date_iso).replace(tzinfo=self.timezone)
        local_end = local_start + timedelta(days=1) - timedelta(seconds=1)
        return local_start.astimezone(ZoneInfo("UTC")).isoformat(), local_end.astimezone(ZoneInfo("UTC")).isoformat()


@lru_cache(maxsize=1)
def load_config() -> Config:
    tz_str = _optional("LOCAL_TIMEZONE", "Asia/Shanghai")
    try:
        tz = ZoneInfo(tz_str)
    except Exception as e:
        raise RuntimeError(f"Invalid LOCAL_TIMEZONE {tz_str!r}: {e}")

    pet_enable_email = _bool("PET_ENABLE_EMAIL", False)

    lang_raw = _optional("PET_LANGUAGE", "zh").lower()
    pet_language = lang_raw if lang_raw in ("zh", "en") else "zh"
    default_pet_name = "Buddy" if pet_language == "en" else "小助"

    provider_raw = _optional("CALENDAR_PROVIDER", "none").lower()
    if provider_raw not in ("google", "apple", "outlook", "none"):
        raise RuntimeError(
            f"Invalid CALENDAR_PROVIDER {provider_raw!r}. Expected google | apple | outlook | none."
        )
    calendar_provider = provider_raw

    # Anthropic auth: the Claude Code CLI accepts either ANTHROPIC_API_KEY
    # (official endpoint) or ANTHROPIC_AUTH_TOKEN (proxy/self-hosted); require
    # at least one to be set. This Config field is primarily used by the SDK
    # child process via env inheritance — the value is not consumed directly.
    api_key_raw = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    auth_token_raw = os.environ.get("ANTHROPIC_AUTH_TOKEN", "").strip()
    if not api_key_raw and not auth_token_raw:
        raise RuntimeError(
            "Missing Anthropic credentials: set either ANTHROPIC_API_KEY (for "
            "the official endpoint) or ANTHROPIC_AUTH_TOKEN (for a proxy like "
            "OpenRouter or a Cloudflare AI Gateway) in .env — or use the tray Settings dialog."
        )
    anthropic_key_field = api_key_raw or auth_token_raw

    def _abs(p: str) -> Path:
        path = Path(p)
        return path if path.is_absolute() else PROJECT_ROOT / path

    def _abs_or_none(name: str) -> Path | None:
        v = _optional_opt(name)
        return _abs(v) if v else None

    # Per-provider requirement check: only fail loud for the chosen provider
    def _conditional_require(name: str, *, needed: bool) -> str | None:
        return _require(name) if needed else _optional_opt(name)

    return Config(
        anthropic_api_key=anthropic_key_field,
        claude_model=_optional("CLAUDE_MODEL", "claude-opus-4-7"),
        timezone=tz,

        github_token=_require("GITHUB_TOKEN"),
        zotero_user_id=_require("ZOTERO_USER_ID"),
        zotero_api_key=_require("ZOTERO_API_KEY"),

        notion_token=_require("NOTION_TOKEN"),
        notion_journal_db_id=_require("NOTION_JOURNAL_DB_ID"),
        notion_task_db_id=_require("NOTION_TASK_DB_ID"),
        notion_journal_title_prop=_optional("NOTION_JOURNAL_TITLE_PROP", "Title"),
        notion_journal_date_prop=_optional("NOTION_JOURNAL_DATE_PROP", "Date"),
        notion_journal_summary_prop=_optional("NOTION_JOURNAL_SUMMARY_PROP", "Summary"),
        notion_task_name_prop=_optional("NOTION_TASK_NAME_PROP", "Name"),
        notion_task_status_prop=_optional("NOTION_TASK_STATUS_PROP", "Status"),
        notion_task_due_prop=_optional("NOTION_TASK_DUE_PROP", "Due"),
        notion_task_priority_prop=_optional("NOTION_TASK_PRIORITY_PROP", "Priority"),

        calendar_provider=calendar_provider,

        google_client_secrets_path=_abs_or_none("GOOGLE_CLIENT_SECRETS_PATH") if calendar_provider != "google" else _abs(_require("GOOGLE_CLIENT_SECRETS_PATH")),
        google_token_cache_path=_abs_or_none("GOOGLE_TOKEN_CACHE_PATH") if calendar_provider != "google" else _abs(_optional("GOOGLE_TOKEN_CACHE_PATH", "token.json")),

        apple_id=_conditional_require("APPLE_ID", needed=calendar_provider == "apple"),
        apple_app_password=_conditional_require("APPLE_APP_PASSWORD", needed=calendar_provider == "apple"),
        apple_calendar_name=_optional_opt("APPLE_CALENDAR_NAME"),

        outlook_client_id=_optional_opt("OUTLOOK_CLIENT_ID"),
        outlook_tenant_id=_optional_opt("OUTLOOK_TENANT_ID"),

        gmail_address=_require("GMAIL_ADDRESS") if pet_enable_email else _optional_opt("GMAIL_ADDRESS"),
        gmail_app_password=_require("GMAIL_APP_PASSWORD") if pet_enable_email else _optional_opt("GMAIL_APP_PASSWORD"),
        email_to=_require("EMAIL_TO") if pet_enable_email else _optional_opt("EMAIL_TO"),

        pet_name=_optional("PET_NAME", default_pet_name),
        pet_language=pet_language,
        pet_enable_email=pet_enable_email,
        pet_sprite=_abs(_optional("PET_SPRITE", "assets/pet/cat_idle.gif")),
        pet_sprite_fallback=_abs(_optional("PET_SPRITE_FALLBACK", "assets/pet/pet_idle.png")),
        pet_tray_icon=_abs(_optional("PET_TRAY_ICON", "assets/pet/tray_icon.png")),
        pet_size=max(64, _int("PET_SIZE", 140)),
        pet_greeting_time=_optional("PET_GREETING_TIME", "08:00"),

        claude_code_projects_dir=_abs(_optional("CLAUDE_CODE_PROJECTS_DIR", str(Path.home() / ".claude" / "projects"))),
        chatgpt_export_dir=_abs(_optional("CHATGPT_EXPORT_DIR", "data/chatgpt")),
        claude_ai_export_dir=_abs(_optional("CLAUDE_AI_EXPORT_DIR", "data/claude_ai")),

        project_root=PROJECT_ROOT,
    )
