"""Google OAuth bootstrap for Calendar readonly access.

First call opens a browser once; afterwards `token.json` is refreshed silently.
"""
from __future__ import annotations

import pickle
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import Resource, build

from .config import load_config

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


def _load_cached(path: Path) -> Credentials | None:
    if not path.exists():
        return None
    try:
        if path.suffix == ".json":
            return Credentials.from_authorized_user_file(str(path), SCOPES)
        with open(path, "rb") as f:
            return pickle.load(f)
    except Exception:
        return None


def _save_cache(creds: Credentials, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(creds.to_json(), encoding="utf-8")


def get_credentials() -> Credentials:
    cfg = load_config()
    creds = _load_cached(cfg.google_token_cache_path)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_cache(creds, cfg.google_token_cache_path)
        return creds

    if not cfg.google_client_secrets_path.exists():
        raise RuntimeError(
            f"Google client secrets not found at {cfg.google_client_secrets_path}. "
            "Download one from Google Cloud Console (Desktop OAuth client)."
        )

    flow = InstalledAppFlow.from_client_secrets_file(str(cfg.google_client_secrets_path), SCOPES)
    creds = flow.run_local_server(port=0)
    _save_cache(creds, cfg.google_token_cache_path)
    return creds


def get_service() -> Resource:
    return build("calendar", "v3", credentials=get_credentials(), cache_discovery=False)
