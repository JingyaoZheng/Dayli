"""Windows DWM helpers used across the GUI.

Two things we need from DWM on Windows 11:

* **Light title bar** on our QDialogs — without ``DWMWA_USE_IMMERSIVE_DARK_MODE``
  the title bar follows the user's system-wide dark mode setting, which leaves
  white-background dialogs with an unreadable dark header strip.
* **Killed rounded corner + border** on the frameless pet window — the default
  "subtle DWM frame" was the ring the user saw around the sprite.

Both calls are no-ops on non-Windows or when DWM is unavailable.
"""
from __future__ import annotations

import ctypes
import sys

# DWMWA_* constants — see learn.microsoft.com/windows/win32/api/dwmapi
_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWCP_DONOTROUND = 1
_DWMWA_BORDER_COLOR = 34
_DWMWA_COLOR_NONE = 0xFFFFFFFE


def _dwm():
    if sys.platform != "win32":
        return None
    try:
        return ctypes.windll.dwmapi
    except Exception:
        return None


def set_light_titlebar(hwnd: int) -> None:
    """Force the title bar into light mode, ignoring the system dark-mode flag."""
    dwm = _dwm()
    if dwm is None or not hwnd:
        return
    try:
        val = ctypes.c_int(0)  # BOOL FALSE = light; TRUE = dark
        dwm.DwmSetWindowAttribute(
            hwnd,
            _DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(val),
            ctypes.sizeof(val),
        )
    except Exception:
        pass


def disable_frameless_decorations(hwnd: int) -> None:
    """For the frameless pet window — no rounded corners, no DWM border."""
    dwm = _dwm()
    if dwm is None or not hwnd:
        return
    try:
        corner = ctypes.c_int(_DWMWCP_DONOTROUND)
        dwm.DwmSetWindowAttribute(
            hwnd, _DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(corner), ctypes.sizeof(corner)
        )
        border = ctypes.c_uint(_DWMWA_COLOR_NONE)
        dwm.DwmSetWindowAttribute(
            hwnd, _DWMWA_BORDER_COLOR, ctypes.byref(border), ctypes.sizeof(border)
        )
    except Exception:
        pass
