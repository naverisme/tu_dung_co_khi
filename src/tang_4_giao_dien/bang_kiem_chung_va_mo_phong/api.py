"""FastAPI router for the isolated V2 quantity control core (slot-tray, bulk, ledger, supervisor)."""

from dataclasses import asdict
import json
import os
from pathlib import Path

import cv2
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
import numpy as np
from pydantic import BaseModel, Field

from src.tang_3_du_lieu_bao_mat.ledger import CustodyLedgerV2
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.pocket_evaluator import build_tray_profile_v2
from src.tang_3_du_lieu_bao_mat.profile_store import (
    list_saved_profiles_v2,
    load_tray_profile_v2,
    save_tray_profile_v2,
    validate_tray_id,
)
from src.tang_2_logic_va_thi_giac.service import QuantityControlServiceV2
from src.dung_chung.types import FiducialSpec, LoadCellReading, PocketSpec, TransactionRequestV2

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
router = APIRouter(prefix="/api/v2/quantity", tags=["quantity-control-v2"])


def resolve_v2_ledger_path() -> Path:
    raw = os.environ.get("VISION_V2_LEDGER_DB", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (REPOSITORY_ROOT / "runtime_data" / "v2_custody_ledger.sqlite3").resolve()


def resolve_v2_profiles_dir() -> Path:
    raw = os.environ.get("VISION_V2_PROFILES_DIR", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (REPOSITORY_ROOT / "runtime_data" / "v2_profiles").resolve()


def get_v2_service() -> QuantityControlServiceV2:
    return QuantityControlServiceV2(CustodyLedgerV2(resolve_v2_ledger_path()))


def _decode_upload_bgr(raw: bytes, label: str) -> np.ndarray:
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError(f"{label}: image is empty or exceeds 50 MB limit.")
    arr = np.frombuffer(raw, dtype=np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"{label}: failed to decode image bytes.")
    return image


def _parse_json_field(raw: str, label: str, expected_type: type):
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError(f"{label}: invalid JSON ({error}).") from error
    if not isinstance(parsed, expected_type):
        raise ValueError(f"{label}: expected {expected_type.__name__}.")
    return parsed


def _parse_corners_optional(raw: str | None, label: str) -> np.ndarray | None:
    if not raw:
        return None
    pts = np.asarray(_parse_json_field(raw, label, list), dtype=np.float32)
    if pts.shape != (4, 2) or not np.isfinite(pts).all():
        raise ValueError(f"{label}: expected 4 finite [x, y] corners.")
    return pts


def _decision_to_dict(decision) -> dict:
    data = asdict(decision)
    data["status"] = decision.status.value
    return data


class LoadCellPayload(BaseModel):
    weight_grams: float
    tare_grams: float
    unit_weight_grams: float = Field(gt=0)
    tolerance_fraction: float = Field(default=0.25, gt=0, lt=0.5)
    timestamp_iso: str = ""


class BulkReconcilePayload(BaseModel):
    transaction_id: str
    tray_id: str
    operator_id: str
    before_reading: LoadCellPayload
    after_reading: LoadCellPayload
    requested_delta: int
    vision_fod_detected: bool = False
    vision_sku_verified: bool | None = True


class LedgerInitPayload(BaseModel):
    pocket_states: dict[str, str]
    storage_mode: str = "SLOT_TRAY"
    overwrite: bool = False


class ResolveDiscrepancyPayload(BaseModel):
    supervisor_id: str
    action: str
    note: str
    override_pocket_states: dict[str, str] = Field(default_factory=dict)


@router.get("/health")
def v2_health():
    return {
        "engine": "vision_v2_physical_first",
        "status": "READY_EXPERIMENTAL",
        "ledger_path": str(resolve_v2_ledger_path()),
        "profiles_dir": str(resolve_v2_profiles_dir()),
        "plc_written": False,
    }


@router.get("/profiles")
def list_v2_profiles():
    return {"profiles": list_saved_profiles_v2(resolve_v2_profiles_dir())}


@router.post("/setup-profile")
async def setup_v2_profile(
    tray_id: str = Form(...),
    px_per_mm: float = Form(...),
    pockets_json: str = Form(...),
    empty_images: list[UploadFile] = File(...),
    occupied_images: list[UploadFile] = File(...),
    fiducial_spec_json: str | None = Form(None),
    initial_pocket_states_json: str | None = Form(None),
    overwrite: bool = Form(False),
):
    try:
        clean_id = validate_tray_id(tray_id)
        profile_dir = resolve_v2_profiles_dir() / clean_id
        if (profile_dir / "profile.json").is_file() and not overwrite:
            raise HTTPException(status_code=409, detail=f"Profile '{clean_id}' already exists.")
        empty_frames = [
            _decode_upload_bgr(await f.read(MAX_UPLOAD_BYTES + 1), f"empty_images[{i}]")
            for i, f in enumerate(empty_images)
        ]
        occupied_frames = [
            _decode_upload_bgr(await f.read(MAX_UPLOAD_BYTES + 1), f"occupied_images[{i}]")
            for i, f in enumerate(occupied_images)
        ]
        raw_pockets = _parse_json_field(pockets_json, "pockets_json", list)
        pockets = [
            PocketSpec(
                pocket_id=str(item["pocket_id"]),
                polygon_px=tuple((int(pt[0]), int(pt[1])) for pt in item["polygon_px"]),
                tool_sku=item.get("tool_sku"),
                required=bool(item.get("required", True)),
            )
            for item in raw_pockets
        ]
        fid_spec = None
        if fiducial_spec_json:
            fid_raw = _parse_json_field(fiducial_spec_json, "fiducial_spec_json", dict)
            fid_spec = FiducialSpec(
                tray_id=str(fid_raw.get("tray_id", clean_id)),
                tag_ids_tl_tr_br_bl=tuple(int(v) for v in fid_raw["tag_ids_tl_tr_br_bl"]),
                tray_width_mm=float(fid_raw["tray_width_mm"]),
                tray_height_mm=float(fid_raw["tray_height_mm"]),
                dictionary_name=str(fid_raw.get("dictionary_name", "DICT_APRILTAG_36h11")),
                tag_margin_mm=float(fid_raw.get("tag_margin_mm", 12.0)),
            )
        init_states = (
            _parse_json_field(initial_pocket_states_json, "initial_pocket_states_json", dict)
            if initial_pocket_states_json
            else {p.pocket_id: "IN_SLOT" for p in pockets}
        )
        profile = build_tray_profile_v2(
            tray_id=clean_id,
            empty_frames_rect=empty_frames,
            occupied_frames_rect=occupied_frames,
            pockets=pockets,
            px_per_mm=float(px_per_mm),
            fiducial_spec=fid_spec,
        )
        save_tray_profile_v2(profile, profile_dir)
        get_v2_service().ledger.initialize_tray(clean_id, init_states, storage_mode="SLOT_TRAY", overwrite=overwrite)
        return {
            "tray_id": profile.tray_id,
            "calibration_status": profile.calibration_status,
            "rectified_size_wh": list(profile.rectified_size_wh),
            "px_per_mm": profile.px_per_mm,
            "pocket_count": len(profile.pockets),
            "has_material_refs": bool(profile.material_references),
            "profile_dir": str(profile_dir),
        }
    except HTTPException:
        raise
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/reconcile-slot")
async def reconcile_slot(
    transaction_id: str = Form(...),
    tray_id: str = Form(...),
    operator_id: str = Form(...),
    before_image: UploadFile = File(...),
    after_image: UploadFile = File(...),
    borrow_pockets_json: str = Form("[]"),
    return_pockets_json: str = Form("[]"),
    mode: str = Form("DECLARED"),
    operator_authenticated: bool = Form(False),
    before_corners_json: str | None = Form(None),
    after_corners_json: str | None = Form(None),
):
    try:
        clean_id = validate_tray_id(tray_id)
        profile_dir = resolve_v2_profiles_dir() / clean_id
        if not (profile_dir / "profile.json").is_file():
            raise HTTPException(status_code=404, detail=f"Profile '{clean_id}' not found.")
        profile = load_tray_profile_v2(profile_dir)
        before_bgr = _decode_upload_bgr(await before_image.read(MAX_UPLOAD_BYTES + 1), "before_image")
        after_bgr = _decode_upload_bgr(await after_image.read(MAX_UPLOAD_BYTES + 1), "after_image")
        before_corners = _parse_corners_optional(before_corners_json, "before_corners_json")
        after_corners = _parse_corners_optional(after_corners_json, "after_corners_json")
        if profile.fiducial_spec is None and (before_corners is None or after_corners is None):
            pw, ph = profile.rectified_size_wh
            if before_bgr.shape[:2] != (ph, pw) or after_bgr.shape[:2] != (ph, pw):
                raise ValueError(
                    f"Frames must match rectified size {(pw, ph)} when no fiducial spec or corners are provided."
                )
            full_corners = np.asarray([[0, 0], [pw - 1, 0], [pw - 1, ph - 1], [0, ph - 1]], dtype=np.float32)
            before_corners = before_corners if before_corners is not None else full_corners
            after_corners = after_corners if after_corners is not None else full_corners

        borrow_list = _parse_json_field(borrow_pockets_json, "borrow_pockets_json", list)
        return_list = _parse_json_field(return_pockets_json, "return_pockets_json", list)
        service = get_v2_service()
        service.register_profile(profile, overwrite_ledger=False)
        req = TransactionRequestV2(
            transaction_id=transaction_id,
            tray_id=clean_id,
            operator_id=operator_id,
            borrow_pockets=tuple(str(p) for p in borrow_list),
            return_pockets=tuple(str(p) for p in return_list),
            mode=mode,
            operator_authenticated=operator_authenticated,
        )
        decision, telemetry = service.process_slot_transaction(
            req, before_bgr, after_bgr, before_corners, after_corners,
        )
        return {"decision": _decision_to_dict(decision), "telemetry": telemetry}
    except HTTPException:
        raise
    except (ValueError, KeyError, FileNotFoundError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/ledger/{tray_id}/init")
def init_v2_ledger(tray_id: str, payload: LedgerInitPayload):
    service = get_v2_service()
    try:
        service.ledger.initialize_tray(
            tray_id, payload.pocket_states, payload.storage_mode, payload.overwrite,
        )
        return service.ledger.get_tray_summary(tray_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/ledger/{tray_id}")
def read_v2_ledger(tray_id: str):
    summary = get_v2_service().ledger.get_tray_summary(tray_id)
    if summary is None:
        raise HTTPException(status_code=404, detail=f"Tray '{tray_id}' not found in V2 ledger.")
    return summary


@router.post("/discrepancies/{discrepancy_id}/resolve")
def resolve_v2_discrepancy(discrepancy_id: int, payload: ResolveDiscrepancyPayload):
    try:
        return get_v2_service().ledger.resolve_discrepancy(
            discrepancy_id=discrepancy_id,
            supervisor_id=payload.supervisor_id,
            action=payload.action,
            note=payload.note,
            override_pocket_states=payload.override_pocket_states,
        )
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/reconcile-bulk")
def reconcile_bulk(payload: BulkReconcilePayload):
    service = get_v2_service()
    try:
        decision = service.process_bulk_transaction(
            transaction_id=payload.transaction_id,
            tray_id=payload.tray_id,
            operator_id=payload.operator_id,
            before_reading=LoadCellReading(**payload.before_reading.model_dump()),
            after_reading=LoadCellReading(**payload.after_reading.model_dump()),
            requested_delta=payload.requested_delta,
            vision_fod_detected=payload.vision_fod_detected,
            vision_sku_verified=payload.vision_sku_verified,
        )
        return _decision_to_dict(decision)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
