"""Durable byte reservations; never automatically delete user evidence."""

from pathlib import Path
from .sổ_yêu_cầu import SổYêuCầu


class NgânSáchBằngChứng:
    def __init__(self, journal: SổYêuCầu, root: Path, max_bytes: int):
        if max_bytes < 1:
            raise ValueError("Evidence budget must be positive.")
        self.journal, self.root, self.max_bytes = journal, root.resolve(), max_bytes
        with journal.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS evidence_usage (id INTEGER PRIMARY KEY, bytes INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS evidence_reservations (inspection_id TEXT PRIMARY KEY, bytes INTEGER NOT NULL)")
            if db.execute("SELECT 1 FROM evidence_usage WHERE id=1").fetchone() is None:
                initial = sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())
                db.execute("INSERT OR IGNORE INTO evidence_usage VALUES (1, ?)", (initial,))

    def reserve(self, inspection_id: str, amount: int):
        if amount < 1:
            raise ValueError("Invalid evidence reservation.")
        with self.journal.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            total = db.execute("SELECT bytes FROM evidence_usage WHERE id=1").fetchone()[0]
            reserved = db.execute("SELECT COALESCE(SUM(bytes), 0) FROM evidence_reservations").fetchone()[0]
            if total + reserved + amount > self.max_bytes:
                raise ValueError("Kho bằng chứng vượt ngân sách; cần xem báo cáo retention, không tự xóa dữ liệu.")
            db.execute("INSERT INTO evidence_reservations VALUES (?, ?)", (inspection_id, amount))

    def finalize(self, inspection_id: str, directory: Path):
        directory = directory.resolve()
        if self.root not in directory.parents or directory.name != inspection_id:
            raise ValueError("Evidence target outside runtime root.")
        actual = sum(p.stat().st_size for p in directory.rglob("*") if p.is_file()) if directory.exists() else 0
        with self.journal.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            found = db.execute("SELECT bytes FROM evidence_reservations WHERE inspection_id=?", (inspection_id,)).fetchone()
            if found is not None:
                db.execute("UPDATE evidence_usage SET bytes=bytes+? WHERE id=1", (actual,))
                db.execute("DELETE FROM evidence_reservations WHERE inspection_id=?", (inspection_id,))

    def account_setup(self, directory: Path):
        directory = directory.resolve()
        if directory.parent != self.root:
            raise ValueError("Setup outside evidence root.")
        size = sum(p.stat().st_size for p in directory.rglob("*") if p.is_file())
        with self.journal.connection() as db:
            db.execute("UPDATE evidence_usage SET bytes=bytes+? WHERE id=1", (size,))

    def metrics(self) -> dict:
        with self.journal.connection() as db:
            size = db.execute("SELECT bytes FROM evidence_usage WHERE id=1").fetchone()[0]
            pending = db.execute("SELECT COALESCE(SUM(bytes), 0) FROM evidence_reservations").fetchone()[0]
        return {"accounted_bytes": size, "reserved_bytes": pending, "limit_bytes": self.max_bytes,
                "automatic_deletion": False,
                "note": "External file additions/deletions require an explicit read-only retention audit and reconciliation."}
