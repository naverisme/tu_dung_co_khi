"""Separate SQLite journal: durable uniqueness/retries, never inventory mutations."""

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import time


class XungĐộtYêuCầu(ValueError):
    pass


class SổYêuCầu:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS profile_claims (
                tray_key TEXT PRIMARY KEY, owner TEXT NOT NULL, state TEXT NOT NULL,
                created REAL NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS inspection_requests (
                request_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL,
                inspection_id TEXT NOT NULL, state TEXT NOT NULL,
                response TEXT, created REAL NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS source_bindings (
                sha256 TEXT NOT NULL, run_id TEXT NOT NULL, tray_key TEXT NOT NULL,
                PRIMARY KEY (sha256, run_id))""")

    def bind_sources(self, run_id: str, tray_key: str, hashes: dict) -> None:
        with self.connection() as db:
            for sha in hashes.values():
                if isinstance(sha, str) and len(sha) == 64:
                    db.execute("INSERT OR REPLACE INTO source_bindings VALUES (?, ?, ?)", (sha, run_id, tray_key))

    def source_runs(self, sha: str) -> list[str]:
        with self.connection() as db:
            return [row["run_id"] for row in db.execute("SELECT run_id FROM source_bindings WHERE sha256=?", (sha,))]

    @contextmanager
    def connection(self):
        db = sqlite3.connect(str(self.path), timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def claim_profile(self, tray_key: str, owner: str) -> None:
        with self.connection() as db:
            try:
                db.execute("INSERT INTO profile_claims VALUES (?, ?, 'PENDING', ?)",
                           (tray_key, owner, time.time()))
            except sqlite3.IntegrityError as error:
                raise XungĐộtYêuCầu("ID khay đã được đăng ký hoặc đang setup ở một tiến trình khác.") from error

    def finish_profile(self, tray_key: str, owner: str, accepted: bool) -> None:
        with self.connection() as db:
            if accepted:
                db.execute("UPDATE profile_claims SET state='ACCEPTED' WHERE tray_key=? AND owner=?",
                           (tray_key, owner))
            else:
                db.execute("DELETE FROM profile_claims WHERE tray_key=? AND owner=? AND state='PENDING'",
                           (tray_key, owner))

    def begin(self, request_id: str, fingerprint: str, inspection_id: str) -> dict | None:
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute("SELECT * FROM inspection_requests WHERE request_id=?", (request_id,)).fetchone()
            if previous:
                if previous["fingerprint"] != fingerprint:
                    raise XungĐộtYêuCầu("Request ID đã dùng với dữ liệu khác; không thể phát lại.")
                if previous["state"] == "COMPLETED":
                    return json.loads(previous["response"])
                raise XungĐộtYêuCầu(f"Yêu cầu đã được nhận ({previous['state']}); không chạy hoặc ghi trùng.")
            db.execute("INSERT INTO inspection_requests VALUES (?, ?, ?, 'RUNNING', NULL, ?)",
                       (request_id, fingerprint, inspection_id, time.time()))
        return None

    def finish(self, request_id: str, state: str, response: dict | None = None) -> None:
        payload = json.dumps(response, ensure_ascii=False, allow_nan=False) if response is not None else None
        with self.connection() as db:
            db.execute("UPDATE inspection_requests SET state=?, response=? WHERE request_id=? AND state='RUNNING'",
                       (state, payload, request_id))

    def summary(self) -> dict:
        with self.connection() as db:
            return {row["state"]: row["count"] for row in db.execute(
                "SELECT state, COUNT(*) AS count FROM inspection_requests GROUP BY state")}

    def status(self, request_id: str) -> dict | None:
        with self.connection() as db:
            row = db.execute("SELECT state, inspection_id, response FROM inspection_requests WHERE request_id=?",
                             (request_id,)).fetchone()
            if row is None:
                return None
            return {"request_id": request_id, "state": row["state"], "inspection_id": row["inspection_id"],
                    "result": json.loads(row["response"]) if row["response"] else None}
