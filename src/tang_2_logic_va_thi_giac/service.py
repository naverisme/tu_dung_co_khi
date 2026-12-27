"""Orchestrator service tying geometry, 1-pass LAB evaluation, Tier-2 veto, reconciliation, and ledger."""

import hashlib
import json
from time import perf_counter

import numpy as np

from .thi_giac_do_vat.change_detector import compare_before_after_pockets
from .thi_giac_do_vat.geometry import detect_and_rectify_fiducial, rectify_explicit_corners
from src.tang_3_du_lieu_bao_mat.ledger import CustodyLedgerV2
from .thi_giac_do_vat.material_verifier import MaterialVerifierV2
from .thi_giac_do_vat.pocket_evaluator import inspect_tray_v2, to_lab_f32
from .reconciliation import reconcile_bulk_load_cell_transaction, reconcile_slot_transaction
from src.dung_chung.types import (
    LoadCellReading,
    PocketState,
    ReconciliationDecisionV2,
    ReconciliationStatus,
    TransactionRequestV2,
    TrayProfileV2,
)


class QuantityControlServiceV2:
    """Single deterministic service for slot-tray vision (+ Tier-2 material veto) and bulk load cells."""

    def __init__(self, ledger: CustodyLedgerV2, material_verifier: MaterialVerifierV2 | None = None):
        self.ledger = ledger
        self.material_verifier = material_verifier or MaterialVerifierV2()
        self.profiles: dict[str, TrayProfileV2] = {}

    def register_profile(
        self,
        profile: TrayProfileV2,
        initial_pocket_states: dict[str, str] | None = None,
        overwrite_ledger: bool = False,
    ) -> None:
        self.profiles[profile.tray_id] = profile
        states = initial_pocket_states or {pid: "IN_SLOT" for pid in profile.pockets}
        self.ledger.initialize_tray(
            profile.tray_id, states, storage_mode=profile.storage_mode.value, overwrite=overwrite_ledger,
        )

    @staticmethod
    def _frame_sha256(frame_bgr: np.ndarray) -> str:
        return hashlib.sha256(np.ascontiguousarray(frame_bgr).tobytes()).hexdigest()

    def _rectify(
        self,
        profile: TrayProfileV2,
        raw_bgr: np.ndarray,
        explicit_corners: np.ndarray | None,
    ):
        if explicit_corners is not None:
            tw = profile.rectified_size_wh[0] / profile.px_per_mm
            th = profile.rectified_size_wh[1] / profile.px_per_mm
            return rectify_explicit_corners(
                raw_bgr, explicit_corners, profile.rectified_size_wh, tw, th, profile.camera_calibration,
            )
        if profile.fiducial_spec is not None:
            return detect_and_rectify_fiducial(
                raw_bgr, profile.fiducial_spec, profile.rectified_size_wh, profile.camera_calibration,
            )
        raise ValueError(f"Tray '{profile.tray_id}' has no fiducial spec and no explicit corners provided.")

    def process_slot_transaction(
        self,
        request: TransactionRequestV2,
        before_raw_bgr: np.ndarray,
        after_raw_bgr: np.ndarray,
        before_corners: np.ndarray | None = None,
        after_corners: np.ndarray | None = None,
        verify_all_occupied: bool = False,
    ) -> tuple[ReconciliationDecisionV2, dict]:
        started = perf_counter()
        if request.tray_id not in self.profiles:
            raise KeyError(f"Tray profile '{request.tray_id}' is not registered.")
        existing = self.ledger.get_transaction(request.transaction_id)
        if existing is not None:
            replay = ReconciliationDecisionV2(
                status=ReconciliationStatus(existing["status"]),
                transaction_id=existing["transaction_id"],
                tray_id=existing["tray_id"],
                operator_id=existing["operator_id"],
                observed_borrowed=tuple(json.loads(existing["observed_borrowed_json"])),
                observed_returned=tuple(json.loads(existing["observed_returned_json"])),
                pre_open_discrepancies=(), undeclared_swaps=(), hazard_pockets=(),
                fod_count=0, review_pockets=(),
                door_close_allowed=bool(existing["door_close_allowed"]),
                carousel_rotation_allowed=bool(existing["carousel_rotation_allowed"]),
                ledger_committed=bool(existing["ledger_committed"]),
                reasons=tuple(json.loads(existing["reasons_json"])),
                elapsed_ms=(perf_counter() - started) * 1000.0,
            )
            return replay, {"idempotent_replay": True}

        profile = self.profiles[request.tray_id]
        rect_before = self._rectify(profile, before_raw_bgr, before_corners)
        rect_after = self._rectify(profile, after_raw_bgr, after_corners)

        # Convert BGR -> LAB exactly ONCE per rectified frame and share across stages.
        before_lab = to_lab_f32(rect_before.rectified_bgr)
        after_lab = to_lab_f32(rect_after.rectified_bgr)

        t_diff = perf_counter()
        static_diffs = compare_before_after_pockets(
            profile, rect_before.rectified_bgr, rect_after.rectified_bgr,
            before_lab=before_lab, after_lab=after_lab,
        )
        diff_ms = (perf_counter() - t_diff) * 1000.0

        before_insp = inspect_tray_v2(
            profile, rect_before.rectified_bgr, rect_before.localization_method, precomputed_lab=before_lab,
        )
        after_insp = inspect_tray_v2(
            profile, rect_after.rectified_bgr, rect_after.localization_method, precomputed_lab=after_lab,
        )

        # Tier-2 Material Anti-Spoofing runs selectively on returned, newly occupied, or changed pockets.
        t_mat = perf_counter()
        material_results = {}
        if after_insp.quality_ok and profile.material_references:
            return_set = set(request.return_pockets)
            for pid, meas in after_insp.pockets.items():
                if (
                    meas.state == PocketState.OCCUPIED
                    and pid in profile.material_references
                    and pid in profile.mask_caches
                    and (
                        verify_all_occupied
                        or before_insp.pockets[pid].state != PocketState.OCCUPIED
                        or pid in return_set
                        or (pid in static_diffs and static_diffs[pid].suspected_swap)
                    )
                ):
                    material_results[pid] = self.material_verifier.verify_pocket(
                        pid, rect_after.rectified_bgr, profile.mask_caches[pid], profile.material_references[pid],
                    )
        material_ms = (perf_counter() - t_mat) * 1000.0

        ledger_states = self.ledger.get_pocket_states(request.tray_id)
        decision = reconcile_slot_transaction(
            request, ledger_states, before_insp, after_insp, static_diffs, material_results=material_results,
        )
        self.ledger.record_decision(
            decision, self._frame_sha256(before_raw_bgr), self._frame_sha256(after_raw_bgr),
        )
        telemetry = {
            "idempotent_replay": False,
            "total_ms": (perf_counter() - started) * 1000.0,
            "rectify_before_ms": rect_before.elapsed_ms,
            "rectify_after_ms": rect_after.elapsed_ms,
            "anti_swap_diff_ms": diff_ms,
            "inspect_before_ms": before_insp.elapsed_ms,
            "inspect_after_ms": after_insp.elapsed_ms,
            "material_verify_ms": material_ms,
            "material_verified_pockets": sorted(material_results.keys()),
            "reconcile_ms": decision.elapsed_ms,
            "localization_method": rect_after.localization_method,
            "calibration_status": profile.calibration_status,
        }
        return decision, telemetry

    def process_bulk_transaction(
        self,
        transaction_id: str,
        tray_id: str,
        operator_id: str,
        before_reading: LoadCellReading,
        after_reading: LoadCellReading,
        requested_delta: int,
        vision_fod_detected: bool = False,
        vision_sku_verified: bool | None = True,
    ) -> ReconciliationDecisionV2:
        self.ledger.initialize_tray(tray_id, {}, storage_mode="BULK_BIN", overwrite=False)
        decision = reconcile_bulk_load_cell_transaction(
            transaction_id=transaction_id, tray_id=tray_id, operator_id=operator_id,
            before_reading=before_reading, after_reading=after_reading,
            requested_delta=requested_delta, vision_fod_detected=vision_fod_detected,
            vision_sku_verified=vision_sku_verified,
        )
        self.ledger.record_decision(decision)
        return decision
