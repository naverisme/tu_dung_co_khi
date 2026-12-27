"""Kiem thu luu tru profile nguyen tu, phat hien sua len checksum va so cai SQLite."""

import sqlite3

import cv2
import numpy as np
import pytest

from src.dung_chung.types import PocketSpec, PocketState, ReconciliationDecisionV2, ReconciliationStatus, StorageMode
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.material_verifier import MaterialVerifierV2
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.pocket_evaluator import build_tray_profile_v2, inspect_tray_v2
from src.tang_3_du_lieu_bao_mat.co_so_du_lieu import apply_standard_schema
from src.tang_3_du_lieu_bao_mat.ledger import CustodyLedgerV2
from src.tang_3_du_lieu_bao_mat.profile_store import (
    list_saved_profiles_v2,
    load_tray_profile_v2,
    save_tray_profile_v2,
)


def _rect_poly(x0: int, y0: int, x1: int, y1: int) -> tuple[tuple[int, int], ...]:
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _make_empty_tray(w: int = 800, h: int = 400, foam_bgr=(38, 40, 44)) -> np.ndarray:
    return np.full((h, w, 3), foam_bgr, dtype=np.uint8)


def _draw_tool(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color=(190, 195, 200)) -> None:
    cv2.rectangle(img, (x0, y0), (x1, y1), color, -1)
    cv2.rectangle(img, (x0 + 4, y0 + 18), (x1 - 4, y1 - 18), (120, 130, 145), 2)


def _build_three_pocket_setup(w: int = 800, h: int = 400):
    pockets = [
        PocketSpec("P1", _rect_poly(100, 80, 190, 320), tool_sku="WRENCH_10"),
        PocketSpec("P2", _rect_poly(196, 80, 286, 320), tool_sku="WRENCH_12"),  # only 6 px gap from P1
        PocketSpec("P3", _rect_poly(360, 80, 450, 320), tool_sku="WRENCH_14"),
    ]
    empty = _make_empty_tray(w, h)
    # Paint recessed pocket floors slightly cyan to mimic foam cutout bottoms.
    for spec in pockets:
        pts = np.asarray(spec.polygon_px, dtype=np.int32)
        cv2.fillPoly(empty, [pts], (120, 95, 40))

    full = empty.copy()
    _draw_tool(full, 112, 95, 178, 305, color=(195, 200, 205))
    _draw_tool(full, 208, 95, 274, 305, color=(185, 195, 210))
    _draw_tool(full, 372, 95, 438, 305, color=(205, 198, 190))

    profile = build_tray_profile_v2(
        tray_id="TRAY_V2_SYNTH",
        empty_frames_rect=[empty],
        occupied_frames_rect=[full],
        pockets=pockets,
        px_per_mm=2.0,
        storage_mode=StorageMode.SLOT_TRAY,
    )
    return profile, empty, full


def test_profile_save_load_roundtrip_and_tamper_detection(tmp_path):
    profile, empty, full = _build_three_pocket_setup()
    profile_dir = tmp_path / "profiles" / profile.tray_id
    save_tray_profile_v2(profile, profile_dir)

    listed = list_saved_profiles_v2(tmp_path / "profiles")
    assert len(listed) == 1
    assert listed[0]["tray_id"] == profile.tray_id
    assert listed[0]["has_material_refs"] is True

    reloaded = load_tray_profile_v2(profile_dir)
    assert reloaded.tray_id == profile.tray_id
    assert reloaded.baseline_lab_f32 is not None
    assert set(reloaded.mask_caches) == {"P1", "P2", "P3"}

    orig_insp = inspect_tray_v2(profile, full)
    load_insp = inspect_tray_v2(reloaded, full)
    assert {k: v.state for k, v in load_insp.pockets.items()} == {k: v.state for k, v in orig_insp.pockets.items()}
    assert inspect_tray_v2(reloaded, empty).pockets["P1"].state == PocketState.VACANT

    verifier = MaterialVerifierV2()
    mat_orig = verifier.verify_pocket("P1", full, profile.mask_caches["P1"], profile.material_references["P1"])
    mat_load = verifier.verify_pocket("P1", full, reloaded.mask_caches["P1"], reloaded.material_references["P1"])
    assert mat_load.passed == mat_orig.passed is True

    # Tamper 1 byte inside arrays.npz -> checksum verification must fail closed.
    npz_path = profile_dir / "arrays.npz"
    raw = bytearray(npz_path.read_bytes())
    raw[-1] ^= 0xFF
    npz_path.write_bytes(bytes(raw))
    with pytest.raises(ValueError, match="checksum"):
        load_tray_profile_v2(profile_dir)


def test_ledger_records_and_resolves_discrepancy(tmp_path):
    ledger = CustodyLedgerV2(tmp_path / "ledger.sqlite3")
    ledger.initialize_tray("T1", {"P1": "IN_SLOT"})
    decision = ReconciliationDecisionV2(
        transaction_id="TX-SPOOF-001",
        tray_id="T1",
        operator_id="EMP01",
        status=ReconciliationStatus.MATERIAL_SPOOF_SUSPECTED,
        observed_borrowed=(),
        observed_returned=("P1",),
        pre_open_discrepancies=(),
        undeclared_swaps=(),
        hazard_pockets=(),
        spoof_pockets=("P1",),
        fod_count=0,
        review_pockets=(),
        ledger_committed=False,
        carousel_rotation_allowed=False,
        door_close_allowed=True,
        reasons=("SPOOF_TEST",),
        elapsed_ms=12.5,
    )
    assert ledger.record_decision(decision) is True
    assert ledger.record_decision(decision) is False  # idempotent replay
    summary = ledger.get_tray_summary("T1")
    assert summary is not None and summary["open_discrepancy_count"] == 1
    disc_id = summary["discrepancies"][0]["discrepancy_id"]
    resolved = ledger.resolve_discrepancy(disc_id, "SUP01", "MARK_LOST", "Da kiem ke")
    assert resolved["action"] == "MARK_LOST"
    assert ledger.get_tray_summary("T1")["open_discrepancy_count"] == 0


def test_standard_database_schema_enforces_single_flight_and_append_only(tmp_path):
    db_file = tmp_path / "standard_cabinet.sqlite3"
    conn = sqlite3.connect(str(db_file))
    try:
        apply_standard_schema(conn)
        ts = "2026-12-27T04:00:00Z"
        conn.execute(
            "INSERT INTO users (user_id, employee_code, full_name, role, created_at_utc, updated_at_utc) "
            "VALUES ('U1', 'NV001', 'Nguyen Van A', 'OPERATOR', ?, ?)",
            (ts, ts),
        )
        conn.execute(
            "INSERT INTO trays (tray_id, display_name, storage_mode, status, updated_at_utc) "
            "VALUES ('T1', 'Khay Co Le', 'SLOT_TRAY', 'ACTIVE', ?)",
            (ts,),
        )
        # Single-Flight Lock rejects lock_id != 1
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO active_sessions (lock_id, op_session_id, user_id, tray_id, intent, state, "
                "started_at_utc, deadline_utc, updated_at_utc) VALUES (2, 'S2', 'U1', 'T1', 'BORROW', 'OPEN', ?, ?, ?)",
                (ts, ts, ts),
            )
        # W4 inventory intent ('RESTOCK') is accepted with lock_id = 1; unknown intent is rejected
        conn.execute(
            "INSERT INTO active_sessions (lock_id, op_session_id, user_id, tray_id, intent, state, "
            "started_at_utc, deadline_utc, updated_at_utc) VALUES (1, 'S-W4', 'U1', 'T1', 'RESTOCK', 'DOOR_OPEN', ?, ?, ?)",
            (ts, ts, ts),
        )
        conn.execute("DELETE FROM active_sessions WHERE lock_id = 1")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO active_sessions (lock_id, op_session_id, user_id, tray_id, intent, state, "
                "started_at_utc, deadline_utc, updated_at_utc) VALUES (1, 'S-BAD', 'U1', 'T1', 'INVALID_OP', 'OPEN', ?, ?, ?)",
                (ts, ts, ts),
            )
        conn.execute(
            "INSERT INTO transactions (tx_id, op_session_id, tray_id, user_id, profile_version, status, "
            "plc_rotation_allowed, borrowed_pockets_json, returned_pockets_json, metrics_json, created_at_utc) "
            "VALUES ('TX1', 'S1', 'T1', 'U1', 1, 'PASS', 1, '[\"P1\"]', '[]', '{}', ?)",
            (ts,),
        )
        conn.execute(
            "INSERT INTO audit_logs (event_at_utc, actor_user_id, actor_role, channel, client_ip, action, "
            "target_type, target_id, prev_hash, row_hash) VALUES (?, 'U1', 'OPERATOR', 'KIOSK_LOCAL', "
            "'127.0.0.1', 'BORROW', 'TRAY', 'T1', '0', 'abc')",
            (ts,),
        )
        with pytest.raises(sqlite3.IntegrityError, match="APPEND_ONLY_TABLE_TRANSACTIONS"):
            conn.execute("UPDATE transactions SET status = 'TAMPERED' WHERE tx_id = 'TX1'")
        with pytest.raises(sqlite3.IntegrityError, match="APPEND_ONLY_TABLE_TRANSACTIONS"):
            conn.execute("DELETE FROM transactions WHERE tx_id = 'TX1'")
        with pytest.raises(sqlite3.IntegrityError, match="APPEND_ONLY_TABLE_AUDIT"):
            conn.execute("UPDATE audit_logs SET action = 'TAMPERED' WHERE seq = 1")
        with pytest.raises(sqlite3.IntegrityError, match="APPEND_ONLY_TABLE_AUDIT"):
            conn.execute("DELETE FROM audit_logs WHERE seq = 1")
    finally:
        conn.close()
