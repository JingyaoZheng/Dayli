"""Calendar provider dispatcher.

Each backend exposes ``fetch_events(since_utc, until_utc, cfg) -> list[dict]``.
``get_provider(name)`` returns the backend module. Selection is driven by
``CALENDAR_PROVIDER`` env var: one of ``google`` / ``apple`` / ``outlook`` / ``none``.
"""
from __future__ import annotations

from . import apple, google, outlook

_BACKENDS = {
    "google": google,
    "apple": apple,
    "outlook": outlook,
}


def get_provider(name: str):
    if name == "none":
        return None
    backend = _BACKENDS.get(name)
    if backend is None:
        raise ValueError(f"Unknown CALENDAR_PROVIDER {name!r}. Valid: google | apple | outlook | none")
    return backend
