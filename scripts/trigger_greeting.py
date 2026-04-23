"""Dev helper: rewind state.json.last_greeted_date so next pet launch re-fires the greeting.

This is NOT a CLI entry point — the user-facing "regenerate now" lives in the tray menu.
Use this during development when you want to iterate on the greeting flow without
restarting Windows or waiting until tomorrow.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state.json"


def main() -> None:
    if STATE.exists():
        try:
            data = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    else:
        data = {}
    data["last_greeted_date"] = ""
    STATE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Reset last_greeted_date in {STATE}. Launch pet.py to re-fire the greeting.")


if __name__ == "__main__":
    main()
