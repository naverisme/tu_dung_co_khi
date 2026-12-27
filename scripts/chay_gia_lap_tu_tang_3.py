"""Thin CLI wrapper delegating to src.ai_vision.setup_runner."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ai_vision.setup_runner import (  # noqa: E402,F401
    _pocket_policy,
    _write_image,
    main,
    run,
)

if __name__ == "__main__":
    main()
