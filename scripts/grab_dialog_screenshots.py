"""Grab PNG snapshots of the persona editor + settings dialog for visual QA.

Spins up a minimal Qt app with the same theme layers pet.py applies, shows
each dialog off-screen, waits a beat for paint to settle, then calls
QWidget.grab() and saves the result under logs/ui_snapshots/.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from gui.theme import APP_QSS, apply_light_palette
from gui.chat_window import ChatWindow
from gui.reports_dialog import ReportsDialog
from gui.pet_window import PetWindow
from gui.settings_dialog import SettingsDialog
from gui.state import State
from src.config import load_config


def _save(dialog, out_path: Path) -> None:
    dialog.setAttribute(Qt.WA_DontShowOnScreen, True)
    dialog.show()
    dialog.adjustSize()
    pix = dialog.grab()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pix.save(str(out_path), "PNG")
    dialog.close()
    print(f"  wrote {out_path.relative_to(ROOT)} ({out_path.stat().st_size} bytes, {pix.width()}x{pix.height()})")


def main() -> int:
    cfg = load_config()
    app = QApplication.instance() or QApplication(sys.argv)
    apply_light_palette(app)
    app.setStyleSheet(APP_QSS)

    out_dir = ROOT / "logs" / "ui_snapshots"

    # Reproduce the real parent chain: menu.py parents dialogs to the pet
    # window, so construct a headless PetWindow and pass it as parent. This
    # catches QSS cascade bugs that a parent=None test misses.
    state = State.load(cfg.state_path)
    pet = PetWindow(
        sprite_path=cfg.pet_sprite,
        fallback_path=cfg.pet_sprite_fallback,
        state=state,
        state_path=cfg.state_path,
        size=cfg.pet_size,
    )

    # Unified settings dialog — parent=pet to catch QSS cascade regressions.
    settings = SettingsDialog(cfg, parent=pet)
    _save(settings, out_dir / "settings_dialog_tab0_persona.png")
    settings._tabs.setCurrentIndex(1)
    _save(settings, out_dir / "settings_dialog_tab1_report.png")
    settings._tabs.setCurrentIndex(2)
    _save(settings, out_dir / "settings_dialog_tab2_api.png")

    # Reports dialog (view + delete in one)
    reports = ReportsDialog(cfg, parent=pet)
    _save(reports, out_dir / "reports_dialog.png")

    chat = ChatWindow(cfg)
    chat.resize(580, 640)
    chat._append_system("这是用来看风格的示例文字")
    chat._append_user("最近有什么新提交？")
    chat._append_assistant_text("今天有 3 个提交，主要是 UI 调整。细节要我列出来吗？")
    _save(chat, out_dir / "chat_window.png")

    QTimer.singleShot(0, app.quit)
    app.exec()
    return 0


if __name__ == "__main__":
    sys.exit(main())
