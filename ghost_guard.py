"""Source-checkout entry point retained from Ghost Guard 1.x."""

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from ghost_guard.cli import main

    raise SystemExit(main())
