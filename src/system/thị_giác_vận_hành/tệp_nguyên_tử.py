"""Atomic publications prevent readers observing partially written JSON."""

import json
from pathlib import Path
import os
import uuid


def ghi_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # A short sibling name avoids Windows MAX_PATH overflow in nested pocket reports.
    temporary = path.with_name(f".v-{uuid.uuid4().hex[:16]}.tmp")
    created = False
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            created = True
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if created:
            temporary.unlink(missing_ok=True)
