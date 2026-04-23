"""Single-instance guard via a named Windows kernel mutex.

Mutex is auto-released by the OS on process exit — safer than a lockfile
that can be orphaned after a crash.
"""
from __future__ import annotations

import ctypes
import sys

_ERROR_ALREADY_EXISTS = 183
_HANDLE: int | None = None  # module-global to prevent GC-ing the mutex handle


def acquire_or_exit(name: str = "Global\\Dayli") -> None:
    """If another instance already holds the mutex, exit(0) cleanly."""
    global _HANDLE
    if sys.platform != "win32":
        return  # non-Windows: skip

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _HANDLE = kernel32.CreateMutexW(None, True, name)
    if ctypes.get_last_error() == _ERROR_ALREADY_EXISTS:
        sys.exit(0)
