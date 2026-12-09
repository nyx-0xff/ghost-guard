"""Entrypoint used only by native builds."""

import os
import sys

from ghost_guard.cli import main

if os.name == "nt" and getattr(sys, "frozen", False):
    import ctypes

    # PyInstaller prefers bundled DLLs. External Git must resolve its own DLLs.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    if not kernel.SetDllDirectoryW(None):
        raise SystemExit(2)

raise SystemExit(main())
