"""Desktop pet entry point. Replaces the old agent.py CLI."""
from __future__ import annotations

import asyncio
import logging
import logging.handlers
import sys
from pathlib import Path

import qasync
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# Single-instance mutex first — before heavy imports so second launch exits fast.
from gui.single_instance import acquire_or_exit

acquire_or_exit()

# Hide the cmd window that would otherwise pop up when pythonw spawns claude.exe.
from gui._win_hide_console import install as _install_no_console

_install_no_console()

from gui.chat_window import ChatWindow
from gui.i18n import pat_reactions
from gui.menu import build_app_menu
from gui.pet_window import PetWindow
from gui.state import State
from gui.summary_flow import maybe_run_morning_greeting, start_greeting_scheduler
from gui.tray import Tray
from src.config import load_config


def _setup_logging(log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)

    # Also echo INFO+ to stderr in case launched from a console
    stream = logging.StreamHandler()
    stream.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    root.addHandler(stream)


def main() -> int:
    cfg = load_config()
    _setup_logging(cfg.log_file)
    log = logging.getLogger("pet")
    log.info("starting — name=%s sprite=%s", cfg.pet_name, cfg.pet_sprite)

    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    from gui.theme import APP_QSS, apply_light_palette
    apply_light_palette(app)
    app.setStyleSheet(APP_QSS)

    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    state = State.load(cfg.state_path)

    chat_window_holder: list[ChatWindow] = []

    def _post_import_regen() -> bool:
        """Auto-refresh the daily report after a zip drop — but only if one's
        already been generated today. Before the first run of the day, the
        normal scheduler is still scheduled to fire, so preempting it here
        would override the user's chosen run time for no gain."""
        today = cfg.local_now().date().isoformat()
        if state.last_greeted_date != today:
            return False
        log.info("auto-regen triggered after zip drop")
        asyncio.create_task(
            maybe_run_morning_greeting(
                pet_window, chat_window_holder[0], state, cfg.state_path, cfg, force=True
            )
        )
        return True

    pet_window = PetWindow(
        sprite_path=cfg.pet_sprite,
        fallback_path=cfg.pet_sprite_fallback,
        state=state,
        state_path=cfg.state_path,
        size=cfg.pet_size,
        pat_reactions=pat_reactions(cfg.pet_language),
        claude_import_dir=cfg.claude_ai_export_dir,
        openai_import_dir=cfg.chatgpt_export_dir,
        lang=cfg.pet_language,
        on_drop_regenerate=_post_import_regen,
    )
    pet_window.show()

    chat_window = ChatWindow(cfg)
    chat_window_holder.append(chat_window)

    pet_window.clicked.connect(lambda: chat_window.open_with_context(None))
    pet_window.bubble_clicked.connect(lambda txt: chat_window.open_with_context(txt))

    async def _regenerate() -> None:
        log.info("manual regenerate triggered from tray")
        await maybe_run_morning_greeting(pet_window, chat_window, state, cfg.state_path, cfg, force=True)

    tray = Tray(
        cfg=cfg,
        pet_window=pet_window,
        chat_window=chat_window,
        on_regenerate=_regenerate,
    )

    # Right-click on the pet itself gets the same menu — fallback when the
    # tray icon is hidden in the overflow area or unresponsive.
    pet_window.set_context_menu(
        build_app_menu(cfg, pet_window, chat_window, _regenerate, parent=pet_window)
    )

    # Greeting scheduler: polls each minute and fires the greeting at/after
    # PET_GREETING_TIME (default 08:00). Handles both "pet runs across the
    # target time" and "pet first launched after the target time on a fresh
    # day" uniformly; the same-day guard inside maybe_run_morning_greeting
    # prevents double-fires.
    with loop:
        loop.create_task(
            start_greeting_scheduler(pet_window, chat_window, state, cfg.state_path, cfg)
        )
        loop.run_forever()

    return 0


if __name__ == "__main__":
    sys.exit(main())
