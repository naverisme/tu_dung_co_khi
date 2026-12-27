"""Custody & Inventory Database Manager.

Manages tool instances, custody tracking (Chain of Custody), and audit logs
using SQLite with WAL (Write-Ahead Logging) mode for industrial fault tolerance.
"""

from typing import Dict, List, Optional, Any
import os
import json
import sqlite3


class CustodyManager:
    """Quản lý CSDL cá thể dao cụ, sổ cái mượn trả và phân quyền trách nhiệm."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.environ.get("VISION_CUSTODY_DB") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "custody.db"))
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self):
        """Khởi tạo schema CSDL nếu chưa tồn tại."""
        with self._get_connection() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS frames (
                frame_id TEXT PRIMARY KEY,
                shelf_level INTEGER NOT NULL,
                name TEXT NOT NULL,
                aruco_marker_id INTEGER,
                relative_tray_layout TEXT
            );

            CREATE TABLE IF NOT EXISTS trays (
                tray_id TEXT PRIMARY KEY,
                frame_id TEXT NOT NULL,
                position_in_frame INTEGER NOT NULL,
                slot_count INTEGER NOT NULL,
                profile_json_path TEXT NOT NULL,
                corners_json TEXT DEFAULT '[]',
                orientation TEXT DEFAULT 'vertical',
                custom_slots_json TEXT DEFAULT '[]',
                FOREIGN KEY (frame_id) REFERENCES frames(frame_id)
            );

            CREATE TABLE IF NOT EXISTS tool_instances (
                tool_uid TEXT PRIMARY KEY,
                model_name TEXT NOT NULL,
                nominal_size_mm REAL,
                current_frame_id TEXT NOT NULL,
                current_tray_id TEXT NOT NULL,
                current_slot_index INTEGER NOT NULL,
                status TEXT DEFAULT 'IN_SLOT',
                master_embedding_json TEXT,
                master_geometry_json TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (current_tray_id) REFERENCES trays(tray_id)
            );

            CREATE TABLE IF NOT EXISTS custody_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                tool_uid TEXT NOT NULL,
                user_id TEXT NOT NULL,
                user_name TEXT NOT NULL,
                action TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                frame_id TEXT NOT NULL,
                tray_id TEXT NOT NULL,
                slot_index INTEGER NOT NULL,
                ai_similarity_pct REAL,
                is_damaged BOOLEAN DEFAULT 0,
                damage_description TEXT,
                before_photo_url TEXT,
                after_photo_url TEXT,
                FOREIGN KEY (tool_uid) REFERENCES tool_instances(tool_uid)
            );
            """)
            try:
                conn.execute("ALTER TABLE trays ADD COLUMN corners_json TEXT DEFAULT '[]'")
            except Exception:
                pass
            try:
                conn.execute("ALTER TABLE trays ADD COLUMN orientation TEXT DEFAULT 'vertical'")
            except Exception:
                pass
            try:
                conn.execute("ALTER TABLE trays ADD COLUMN custom_slots_json TEXT DEFAULT '[]'")
            except Exception:
                pass
            try:
                conn.execute("ALTER TABLE tool_instances ADD COLUMN master_geometry_json TEXT")
            except Exception:
                pass

    def get_all_frames(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM frames ORDER BY shelf_level ASC")
            return [dict(row) for row in cur.fetchall()]

    def get_frame_by_shelf(self, shelf_level: int) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM frames WHERE shelf_level = ?", (shelf_level,))
            row = cur.fetchone()
            return dict(row) if row else None

    def get_tray(self, tray_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM trays WHERE tray_id = ?", (tray_id,))
            row = cur.fetchone()
            return dict(row) if row else None

    def get_trays_by_frame(self, frame_id: str) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM trays WHERE frame_id = ? ORDER BY position_in_frame ASC", (frame_id,))
            return [dict(row) for row in cur.fetchall()]

    def get_registered_catalog(self, tray_id: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
        """
        Lấy từ điển danh mục toàn bộ dụng cụ đã đăng ký:
        tool_uid -> {
            'name': model_name,
            'embedding': list of float,
            'geometry': dict of geometric metrics,
            'tray_id': current_tray_id,
            'slot_index': current_slot_index,
            'nominal_size': nominal_size_mm,
            'status': status
        }
        """
        catalog = {}
        with self._get_connection() as conn:
            cur = conn.cursor()
            if tray_id:
                cur.execute("SELECT * FROM tool_instances WHERE current_tray_id = ?", (tray_id,))
            else:
                cur.execute("SELECT * FROM tool_instances")
            
            for row in cur.fetchall():
                r = dict(row)
                emb = None
                geo = None
                if r.get("master_embedding_json"):
                    try:
                        emb = json.loads(r["master_embedding_json"])
                    except Exception:
                        emb = None
                if r.get("master_geometry_json"):
                    try:
                        geo = json.loads(r["master_geometry_json"])
                    except Exception:
                        geo = None
                catalog[r["tool_uid"]] = {
                    "name": r["model_name"],
                    "embedding": emb,
                    "geometry": geo,
                    "master_geometry": geo,
                    "tray_id": r["current_tray_id"],
                    "frame_id": r["current_frame_id"],
                    "slot_index": r["current_slot_index"],
                    "nominal_size": r["nominal_size_mm"],
                    "status": r["status"]
                }
        return catalog

    def register_tool_instance(
        self,
        tool_uid: str,
        model_name: str,
        frame_id: str,
        tray_id: str,
        slot_index: int,
        nominal_size_mm: Optional[float] = None,
        master_embedding: Optional[List[float]] = None,
        master_geometry: Optional[Dict[str, Any]] = None
    ) -> bool:
        emb_json = json.dumps(master_embedding) if master_embedding is not None else None
        geo_json = json.dumps(master_geometry) if master_geometry is not None else None
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO tool_instances 
                (tool_uid, model_name, nominal_size_mm, current_frame_id, current_tray_id, current_slot_index, master_embedding_json, master_geometry_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(tool_uid) DO UPDATE SET
                model_name=excluded.model_name,
                nominal_size_mm=excluded.nominal_size_mm,
                current_frame_id=excluded.current_frame_id,
                current_tray_id=excluded.current_tray_id,
                current_slot_index=excluded.current_slot_index,
                master_embedding_json=excluded.master_embedding_json,
                master_geometry_json=excluded.master_geometry_json;
            """, (tool_uid, model_name, nominal_size_mm, frame_id, tray_id, slot_index, emb_json, geo_json))
            conn.commit()
            return True

    def delete_tool_instance(self, tool_uid: str) -> bool:
        """Xóa một cá thể dao cụ khỏi CSDL."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM tool_instances WHERE tool_uid = ?", (tool_uid,))
            conn.commit()
            return True

    def delete_tool_by_slot(self, tray_id: str, slot_index: int) -> bool:
        """Xóa dao cụ gán tại hốc rãnh cụ thể của khay."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM tool_instances WHERE current_tray_id = ? AND current_slot_index = ?", (tray_id, slot_index))
            conn.commit()
            return True

    def clear_all_tools(self, tray_id: Optional[str] = None) -> int:
        """Xóa toàn bộ cá thể dao cụ khỏi CSDL (hoặc theo tray_id nếu chỉ định)."""
        with self._get_connection() as conn:
            cur = conn.cursor()
            if tray_id:
                cur.execute("DELETE FROM tool_instances WHERE current_tray_id = ?", (tray_id,))
            else:
                cur.execute("DELETE FROM tool_instances")
            deleted_count = cur.rowcount
            conn.commit()
            return deleted_count

    def record_borrow(
        self,
        tool_uid: str,
        user_id: str,
        user_name: str,
        frame_id: str,
        tray_id: str,
        slot_index: int,
        photo_url: str = ""
    ) -> bool:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE tool_instances SET status = 'BORROWED' WHERE tool_uid = ?", (tool_uid,))
            cur.execute("""
            INSERT INTO custody_logs
                (tool_uid, user_id, user_name, action, frame_id, tray_id, slot_index, before_photo_url)
            VALUES (?, ?, ?, 'BORROW', ?, ?, ?, ?)
            """, (tool_uid, user_id, user_name, frame_id, tray_id, slot_index, photo_url))
            conn.commit()
            return True

    def record_return(
        self,
        tool_uid: str,
        user_id: str,
        user_name: str,
        frame_id: str,
        tray_id: str,
        slot_index: int,
        ai_similarity_pct: float = 100.0,
        is_damaged: bool = False,
        damage_desc: str = "",
        photo_url: str = ""
    ) -> bool:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE tool_instances SET status = 'IN_SLOT' WHERE tool_uid = ?", (tool_uid,))
            cur.execute("""
            INSERT INTO custody_logs
                (tool_uid, user_id, user_name, action, frame_id, tray_id, slot_index, 
                 ai_similarity_pct, is_damaged, damage_description, after_photo_url)
            VALUES (?, ?, ?, 'RETURN', ?, ?, ?, ?, ?, ?, ?)
            """, (tool_uid, user_id, user_name, frame_id, tray_id, slot_index,
                  ai_similarity_pct, int(is_damaged), damage_desc, photo_url))
            conn.commit()
            return True

    def record_violation(
        self,
        tool_uid: str,
        user_id: str,
        user_name: str,
        action: str,
        frame_id: str,
        tray_id: str,
        slot_index: int,
        reason: str = "",
        before_photo_url: str = "",
        after_photo_url: str = ""
    ) -> bool:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO custody_logs
                (tool_uid, user_id, user_name, action, frame_id, tray_id, slot_index,
                 damage_description, before_photo_url, after_photo_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (tool_uid, user_id, user_name, action, frame_id, tray_id, slot_index,
                  reason, before_photo_url, after_photo_url))
            conn.commit()
            return True

    def get_custody_logs(self, tool_uid: Optional[str] = None, limit: int = 30) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            if tool_uid:
                cur.execute(
                    "SELECT * FROM custody_logs WHERE tool_uid = ? ORDER BY timestamp DESC LIMIT ?",
                    (tool_uid, limit)
                )
            else:
                cur.execute(
                    "SELECT * FROM custody_logs ORDER BY timestamp DESC LIMIT ?",
                    (limit,)
                )
            return [dict(row) for row in cur.fetchall()]

    def get_stats(self) -> Dict[str, int]:
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM tool_instances")
            total = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM tool_instances WHERE status = 'IN_SLOT'")
            in_slot = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM tool_instances WHERE status = 'BORROWED'")
            borrowed = cur.fetchone()[0]
            return {
                "total_tools": total,
                "in_slot": in_slot,
                "borrowed": borrowed,
                "missing_anomaly": max(0, total - (in_slot + borrowed))
            }
