"""Identity rules for accepted offline tray setup profiles."""

import json
from pathlib import Path
import unicodedata


def normalize_tray_id(value: str) -> str:
    """Keep the displayed tray ID while rejecting ambiguous input."""
    if not isinstance(value, str):
        raise ValueError("ID khay phải là chuỗi ký tự.")
    tray_id = unicodedata.normalize("NFC", value.strip())
    if not tray_id or len(tray_id) > 80 or any(ord(char) < 32 for char in tray_id):
        raise ValueError("ID khay phải có 1–80 ký tự và không chứa ký tự điều khiển.")
    return tray_id


def tray_id_key(value: str) -> str:
    """Compare tray IDs without case or Unicode composition differences."""
    return normalize_tray_id(value).casefold()


def accepted_runs_for_tray(runs_dir: Path, tray_id: str) -> list[str]:
    """Find accepted runs already claiming this tray ID; rejected runs are retryable."""
    key = tray_id_key(tray_id)
    matches = []
    if not runs_dir.is_dir():
        return matches
    for folder in runs_dir.iterdir():
        if not folder.is_dir() or len(folder.name) != 32 or any(c not in "0123456789abcdef" for c in folder.name.lower()):
            continue
        report_path = folder / "result.json"
        if not report_path.is_file():
            continue
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            if report.get("setup_accepted") is True and tray_id_key(report.get("tray_id", report.get("setup_id", ""))) == key:
                matches.append(folder.name)
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            continue
    return sorted(matches)


def accepted_runs_for_source_hash(runs_dir: Path, image_sha256: str) -> list[dict]:
    """Identify a setup capture uploaded again under a different selected tray."""
    matches = []
    if not runs_dir.is_dir():
        return matches
    for folder in runs_dir.iterdir():
        if not folder.is_dir() or len(folder.name) != 32 or any(c not in "0123456789abcdef" for c in folder.name.lower()):
            continue
        report_path = folder / "result.json"
        if not report_path.is_file():
            continue
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            if report.get("setup_accepted") is True and image_sha256 in report.get("source_hashes", {}).values():
                matches.append({"run_id": folder.name, "tray_id": report.get("setup_id", "")})
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            continue
    return matches
