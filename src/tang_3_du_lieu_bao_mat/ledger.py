"""Atomic SQLite WAL custody ledger for the V2 quantity control core."""

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

from src.dung_chung.types import ReconciliationDecisionV2, ReconciliationStatus


class CustodyLedgerV2:
    """Authoritative per-pocket custody state, transactions, and immutable discrepancy log."""

    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS v2_trays (
                tray_id TEXT PRIMARY KEY,
                storage_mode TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS v2_pocket_states (
                tray_id TEXT NOT NULL,
                pocket_id TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('IN_SLOT', 'BORROWED')),
                holder_operator_id TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (tray_id, pocket_id),
                FOREIGN KEY (tray_id) REFERENCES v2_trays(tray_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS v2_transactions (
                transaction_id TEXT PRIMARY KEY,
                tray_id TEXT NOT NULL,
                operator_id TEXT NOT NULL,
                status TEXT NOT NULL,
                observed_borrowed_json TEXT NOT NULL,
                observed_returned_json TEXT NOT NULL,
                ledger_committed INTEGER NOT NULL,
                carousel_rotation_allowed INTEGER NOT NULL,
                door_close_allowed INTEGER NOT NULL,
                reasons_json TEXT NOT NULL,
                before_sha256 TEXT DEFAULT '',
                after_sha256 TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS v2_discrepancies (
                discrepancy_id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_id TEXT NOT NULL,
                tray_id TEXT NOT NULL,
                operator_id TEXT NOT NULL,
                status TEXT NOT NULL,
                detail_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (transaction_id) REFERENCES v2_transactions(transaction_id)
            );

            CREATE TABLE IF NOT EXISTS v2_resolutions (
                resolution_id INTEGER PRIMARY KEY AUTOINCREMENT,
                discrepancy_id INTEGER NOT NULL UNIQUE,
                supervisor_id TEXT NOT NULL,
                action TEXT NOT NULL CHECK(action IN ('ACCEPT_OBSERVED_STATE', 'KEEP_LEDGER_STATE', 'MARK_LOST')),
                note TEXT NOT NULL,
                override_pocket_states_json TEXT NOT NULL DEFAULT '{}',
                resolved_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (discrepancy_id) REFERENCES v2_discrepancies(discrepancy_id)
            );
            """)

    def initialize_tray(
        self,
        tray_id: str,
        pocket_states: dict[str, str],
        storage_mode: str = "SLOT_TRAY",
        overwrite: bool = False,
    ) -> None:
        if not tray_id or storage_mode not in ("SLOT_TRAY", "BULK_BIN"):
            raise ValueError("Invalid tray_id or storage_mode.")
        for pid, state in pocket_states.items():
            if not pid or state not in ("IN_SLOT", "BORROWED"):
                raise ValueError(f"Invalid pocket state for '{pid}': '{state}'.")
        with self._connect() as conn:
            existing = conn.execute("SELECT tray_id FROM v2_trays WHERE tray_id = ?", (tray_id,)).fetchone()
            if existing and not overwrite:
                return
            conn.execute(
                "INSERT INTO v2_trays (tray_id, storage_mode) VALUES (?, ?) "
                "ON CONFLICT(tray_id) DO UPDATE SET storage_mode = excluded.storage_mode",
                (tray_id, storage_mode),
            )
            if overwrite:
                conn.execute("DELETE FROM v2_pocket_states WHERE tray_id = ?", (tray_id,))
            conn.executemany(
                "INSERT INTO v2_pocket_states (tray_id, pocket_id, state, holder_operator_id) "
                "VALUES (?, ?, ?, NULL)",
                [(tray_id, pid, state) for pid, state in pocket_states.items()],
            )

    def get_pocket_states(self, tray_id: str) -> dict[str, str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT pocket_id, state FROM v2_pocket_states WHERE tray_id = ? ORDER BY pocket_id",
                (tray_id,),
            ).fetchall()
        return {row["pocket_id"]: row["state"] for row in rows}

    def get_transaction(self, transaction_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM v2_transactions WHERE transaction_id = ?", (transaction_id,),
            ).fetchone()
        return dict(row) if row else None

    def get_tray_summary(self, tray_id: str) -> dict | None:
        with self._connect() as conn:
            tray = conn.execute("SELECT * FROM v2_trays WHERE tray_id = ?", (tray_id,)).fetchone()
            if not tray:
                return None
            pockets = conn.execute(
                "SELECT pocket_id, state, holder_operator_id, updated_at FROM v2_pocket_states "
                "WHERE tray_id = ? ORDER BY pocket_id",
                (tray_id,),
            ).fetchall()
            txs = conn.execute(
                "SELECT transaction_id, operator_id, status, ledger_committed, created_at "
                "FROM v2_transactions WHERE tray_id = ? ORDER BY rowid DESC LIMIT 20",
                (tray_id,),
            ).fetchall()
            discs = conn.execute(
                "SELECT d.discrepancy_id, d.transaction_id, d.operator_id, d.status, d.detail_json, d.created_at, "
                "r.resolution_id, r.supervisor_id, r.action AS resolution_action, "
                "r.note AS resolution_note, r.resolved_at "
                "FROM v2_discrepancies d "
                "LEFT JOIN v2_resolutions r ON r.discrepancy_id = d.discrepancy_id "
                "WHERE d.tray_id = ? ORDER BY d.discrepancy_id DESC LIMIT 50",
                (tray_id,),
            ).fetchall()
            open_count = conn.execute(
                "SELECT COUNT(*) AS cnt FROM v2_discrepancies d "
                "LEFT JOIN v2_resolutions r ON r.discrepancy_id = d.discrepancy_id "
                "WHERE d.tray_id = ? AND r.resolution_id IS NULL",
                (tray_id,),
            ).fetchone()["cnt"]
        disc_rows = [{**dict(r), "resolved": r["resolution_id"] is not None} for r in discs]
        return {
            "tray_id": tray["tray_id"],
            "storage_mode": tray["storage_mode"],
            "pockets": [dict(r) for r in pockets],
            "recent_transactions": [dict(r) for r in txs],
            "discrepancies": disc_rows,
            "open_discrepancy_count": int(open_count),
        }

    def resolve_discrepancy(
        self,
        discrepancy_id: int,
        supervisor_id: str,
        action: str,
        note: str,
        override_pocket_states: dict[str, str] | None = None,
    ) -> dict:
        """Record an immutable supervisor resolution and optionally update custody states."""
        sup = supervisor_id.strip()
        clean_note = note.strip()
        if not sup or not clean_note:
            raise ValueError("supervisor_id and note must be non-empty.")
        if action not in ("ACCEPT_OBSERVED_STATE", "KEEP_LEDGER_STATE", "MARK_LOST"):
            raise ValueError(f"Invalid resolution action '{action}'.")
        overrides = dict(override_pocket_states or {})
        for pid, state in overrides.items():
            if not pid or state not in ("IN_SLOT", "BORROWED"):
                raise ValueError(f"Invalid override pocket state for '{pid}': '{state}'.")
        with self._connect() as conn:
            disc = conn.execute(
                "SELECT discrepancy_id, tray_id FROM v2_discrepancies WHERE discrepancy_id = ?",
                (int(discrepancy_id),),
            ).fetchone()
            if disc is None:
                raise KeyError(f"Discrepancy {discrepancy_id} not found.")
            already = conn.execute(
                "SELECT resolution_id FROM v2_resolutions WHERE discrepancy_id = ?",
                (int(discrepancy_id),),
            ).fetchone()
            if already is not None:
                raise ValueError(f"Discrepancy {discrepancy_id} is already resolved.")
            cur = conn.execute(
                "INSERT INTO v2_resolutions (discrepancy_id, supervisor_id, action, note, override_pocket_states_json) "
                "VALUES (?, ?, ?, ?, ?)",
                (int(discrepancy_id), sup, action, clean_note, json.dumps(overrides)),
            )
            for pid, state in overrides.items():
                holder = sup if state == "BORROWED" else None
                conn.execute(
                    "UPDATE v2_pocket_states SET state = ?, holder_operator_id = ?, "
                    "updated_at = CURRENT_TIMESTAMP WHERE tray_id = ? AND pocket_id = ?",
                    (state, holder, disc["tray_id"], pid),
                )
            resolution_id = int(cur.lastrowid)
        return {
            "resolution_id": resolution_id,
            "discrepancy_id": int(discrepancy_id),
            "tray_id": disc["tray_id"],
            "supervisor_id": sup,
            "action": action,
            "note": clean_note,
            "override_pocket_states": overrides,
        }

    def record_decision(
        self,
        decision: ReconciliationDecisionV2,
        before_sha256: str = "",
        after_sha256: str = "",
    ) -> bool:
        """Atomically record transaction, discrepancy (if any), and pocket updates.

        Returns True when newly inserted, False on idempotent replay.
        """
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT transaction_id FROM v2_transactions WHERE transaction_id = ?",
                (decision.transaction_id,),
            ).fetchone()
            if existing:
                return False
            conn.execute(
                "INSERT INTO v2_transactions ("
                "transaction_id, tray_id, operator_id, status, observed_borrowed_json, "
                "observed_returned_json, ledger_committed, carousel_rotation_allowed, "
                "door_close_allowed, reasons_json, before_sha256, after_sha256"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    decision.transaction_id, decision.tray_id, decision.operator_id,
                    decision.status.value, json.dumps(list(decision.observed_borrowed)),
                    json.dumps(list(decision.observed_returned)), int(decision.ledger_committed),
                    int(decision.carousel_rotation_allowed), int(decision.door_close_allowed),
                    json.dumps(list(decision.reasons)), before_sha256, after_sha256,
                ),
            )
            if decision.ledger_committed:
                for pid in decision.observed_borrowed:
                    conn.execute(
                        "UPDATE v2_pocket_states SET state = 'BORROWED', holder_operator_id = ?, "
                        "updated_at = CURRENT_TIMESTAMP WHERE tray_id = ? AND pocket_id = ?",
                        (decision.operator_id, decision.tray_id, pid),
                    )
                for pid in decision.observed_returned:
                    conn.execute(
                        "UPDATE v2_pocket_states SET state = 'IN_SLOT', holder_operator_id = NULL, "
                        "updated_at = CURRENT_TIMESTAMP WHERE tray_id = ? AND pocket_id = ?",
                        (decision.tray_id, pid),
                    )
            if decision.status != ReconciliationStatus.PASS:
                detail = {
                    "pre_open_discrepancies": list(decision.pre_open_discrepancies),
                    "undeclared_swaps": list(decision.undeclared_swaps),
                    "spoof_pockets": list(decision.spoof_pockets),
                    "hazard_pockets": list(decision.hazard_pockets),
                    "fod_count": decision.fod_count,
                    "review_pockets": list(decision.review_pockets),
                    "reasons": list(decision.reasons),
                }
                conn.execute(
                    "INSERT INTO v2_discrepancies (transaction_id, tray_id, operator_id, status, detail_json) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (decision.transaction_id, decision.tray_id, decision.operator_id,
                     decision.status.value, json.dumps(detail, ensure_ascii=False)),
                )
        return True
