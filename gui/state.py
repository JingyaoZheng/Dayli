"""Persistent state for the pet: last-greeted date, window geometry."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class State:
    last_greeted_date: str = ""        # YYYY-MM-DD in local tz
    window_x: int | None = None
    window_y: int | None = None

    @classmethod
    def load(cls, path: Path) -> "State":
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return cls()
            return cls(
                last_greeted_date=str(raw.get("last_greeted_date", "") or ""),
                window_x=raw.get("window_x"),
                window_y=raw.get("window_y"),
            )
        except (OSError, json.JSONDecodeError):
            return cls()

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
