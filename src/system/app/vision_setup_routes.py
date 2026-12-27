"""Image setup/profile APIs; runtime journal is separate from inventory/Modbus."""

import base64
import hashlib
import json
import os
from pathlib import Path
import threading
from time import perf_counter
import uuid

import cv2
import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, Request
from starlette.concurrency import run_in_threadpool

from src.ai_vision.setup_runner import run as run_setup_pipeline
from src.ai_vision.trình_bày.ảnh_chẩn_đoán import vẽ_góc_khay as _tray_overlay
from src.ai_vision.các_mô_đun.đăng_ký_góc_khay import tham_chiếu_bốn_góc
from src.ai_vision.preprocessing import TrayRectifier
from src.ai_vision.preprocessing.giải_mã_ảnh import giải_mã_ảnh_an_toàn
from .vision_setup_identity import (
    accepted_runs_for_source_hash,
    accepted_runs_for_tray,
    normalize_tray_id,
    tray_id_key,
)
from src.system.thị_giác_vận_hành.dịch_vụ import DịchVụThịGiác, HếtHạnXửLý
from src.system.thị_giác_vận_hành.hàng_đợi import HàngĐợiĐầy
from src.system.thị_giác_vận_hành.sổ_yêu_cầu import XungĐộtYêuCầu


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def resolve_runs_dir(repo_root: Path = REPOSITORY_ROOT) -> Path:
    """Resolve persistent profile storage outside scratch_crops/ by default."""
    raw = os.environ.get("VISION_RUNTIME_DIR", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (repo_root / "runtime_data" / "vision_setup_profiles").resolve()


RUNS_DIR = resolve_runs_dir()
RUNS_DIR.mkdir(parents=True, exist_ok=True)
router = APIRouter(prefix="/api/vision-setup", tags=["offline-vision-setup"])
operation_router = APIRouter(prefix="/api/operation", tags=["profile-vision-runtime"])
SETUP_ID_LOCK = threading.Lock()
PENDING_TRAY_IDS: set[str] = set()
RUNTIME_SERVICES: dict[str, DịchVụThịGiác] = {}
RUNTIME_LOCK = threading.Lock()


def get_runtime_service() -> DịchVụThịGiác:
    key = str(RUNS_DIR.resolve())
    with RUNTIME_LOCK:
        if key not in RUNTIME_SERVICES:
            policy_path = REPOSITORY_ROOT / "config" / "các_mô_đun" / "vận_hành_thị_giác.json"
            policy = json.loads(policy_path.read_text(encoding="utf-8"))
            RUNTIME_SERVICES[key] = DịchVụThịGiác(RUNS_DIR, policy)
        return RUNTIME_SERVICES[key]


def close_runtime_services() -> None:
    with RUNTIME_LOCK:
        services = list(RUNTIME_SERVICES.values())
        RUNTIME_SERVICES.clear()
    for service in services:
        service.close()


def _decode_image(content: bytes, label: str) -> np.ndarray:
    if not content or len(content) > 50 * 1024 * 1024:
        raise ValueError(f"{label}: ảnh rỗng hoặc vượt giới hạn 50 MB.")
    policy_path = REPOSITORY_ROOT / "config" / "các_mô_đun" / "vận_hành_thị_giác.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    try:
        return giải_mã_ảnh_an_toàn(content, policy["input"]["max_decoded_pixels"])
    except ValueError as error:
        raise ValueError(f"{label}: {error}") from error


def _parse_corners(raw: str, label: str) -> np.ndarray:
    try:
        points = np.asarray(json.loads(raw), dtype=np.float32)
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise ValueError(f"{label}: không đọc được bốn góc khay.") from error
    if points.shape != (4, 2) or not np.isfinite(points).all():
        raise ValueError(f"{label}: cần đúng bốn điểm TL, TR, BR, BL.")
    return points


def _size_from_corners(points: np.ndarray) -> tuple[int, int]:
    widths = [np.linalg.norm(points[1] - points[0]), np.linalg.norm(points[2] - points[3])]
    heights = [np.linalg.norm(points[3] - points[0]), np.linalg.norm(points[2] - points[1])]
    return max(2, round(float(max(widths)))), max(2, round(float(max(heights))))


def _rectify_pair(empty_bytes: bytes, occupied_bytes: bytes, empty_corners_raw: str,
                  occupied_corners_raw: str, camera_id: str = "browser-upload") -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    empty = _decode_image(empty_bytes, "Ảnh khay trống")
    occupied = _decode_image(occupied_bytes, "Ảnh khay có vật")
    empty_corners = _parse_corners(empty_corners_raw, "Ảnh khay trống")
    occupied_corners = _parse_corners(occupied_corners_raw, "Ảnh khay có vật")
    rectifier = TrayRectifier(_size_from_corners(empty_corners))
    camera_model = _camera_model(camera_id)
    if camera_model:
        from src.ai_vision.preprocessing.chuẩn_hóa_camera import BộKhửMéoCamera
        normalizer = BộKhửMéoCamera(camera_model)
        empty_input, empty_points = normalizer.apply(empty, empty_corners)
        occupied_input, occupied_points = normalizer.apply(occupied, occupied_corners)
    else:
        empty_input, empty_points = empty, empty_corners
        occupied_input, occupied_points = occupied, occupied_corners
    empty_rect = rectifier.rectify(empty_input, empty_points).rectified_bgr
    occupied_rect = rectifier.rectify(occupied_input, occupied_points).rectified_bgr
    return empty, occupied, empty_rect, occupied_rect


def _camera_model(camera_id: str) -> dict | None:
    policy_path = REPOSITORY_ROOT / "config" / "các_mô_đun" / "vận_hành_thị_giác.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    return policy.get("cameras", {}).get(camera_id)


def _jpeg_data_url(image: np.ndarray) -> str:
    ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if not ok:
        raise ValueError("Không mã hóa được ảnh xem trước.")
    return "data:image/jpeg;base64," + base64.b64encode(encoded.tobytes()).decode("ascii")


def _reference_upload_metadata(setup_root: Path, tray_id: str, content: bytes, filename: str | None) -> dict:
    path = setup_root / "setup_reference" / "setup.json"
    return {"input_token": get_runtime_service().inputs.put(content, filename, setup_root.name, tray_id),
            "profile_revision": hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None}


@router.get("/saved")
def list_saved_setup_profiles():
    profiles = []
    for folder in RUNS_DIR.iterdir():
        if not folder.is_dir() or len(folder.name) != 32:
            continue
        report_path = folder / "result.json"
        setup_dir = folder / "setup_reference"
        if not report_path.is_file() or not (setup_dir / "setup.json").is_file():
            continue
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            manifest = json.loads((setup_dir / "setup.json").read_text(encoding="utf-8"))
            setup_id = normalize_tray_id(manifest["setup_id"])
            memory_path = setup_dir / "memory.json"
            if memory_path.is_file():
                memory = json.loads(memory_path.read_text(encoding="utf-8"))
            else:
                memory = {"memory_note": "Chưa có bảng RAM; profile chỉ được nạp khi sử dụng."}
            profiles.append({"run_id": folder.name, "setup_id": setup_id,
                             "tray_id": setup_id,
                             "profile_revision": hashlib.sha256((setup_dir / "setup.json").read_bytes()).hexdigest(),
                             "setup_accepted": report.get("setup_accepted", False),
                             "created_timestamp": report_path.stat().st_mtime,
                             "pocket_count": len(manifest["pockets"]),
                             "memory_usage": memory})
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            continue
    profiles.sort(key=lambda item: item["created_timestamp"], reverse=True)
    accepted_counts = {}
    for profile in profiles:
        if profile["setup_accepted"]:
            key = tray_id_key(profile["tray_id"])
            accepted_counts[key] = accepted_counts.get(key, 0) + 1
    for profile in profiles:
        profile["duplicate_accepted_tray_ids"] = accepted_counts.get(tray_id_key(profile["tray_id"]), 0)
    return {"profiles": profiles}


def _selected_profile(run_id: str, tray_id: str) -> tuple[Path, dict]:
    """Bind a requested tray ID to one immutable setup run."""
    if len(run_id) != 32 or any(char not in "0123456789abcdef" for char in run_id.lower()):
        raise ValueError("Mã phiên setup không hợp lệ.")
    setup_root = RUNS_DIR / run_id.lower()
    report_path = setup_root / "result.json"
    if not report_path.is_file():
        raise ValueError("Không tìm thấy phiên setup đã chọn.")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("setup_accepted") is not True:
        raise ValueError("Setup chưa qua cổng chất lượng, không thể dùng để kiểm tra.")
    saved_tray_id = report.get("tray_id", report.get("setup_id"))
    if not isinstance(saved_tray_id, str) or tray_id_key(saved_tray_id) != tray_id_key(tray_id):
        raise ValueError("ID khay không khớp phiên setup đã chọn. Hãy nạp lại đúng profile khay.")
    return setup_root, report


def _transfer_corners(empty: np.ndarray, occupied: np.ndarray,
                      empty_corners: np.ndarray, method: str = "SIFT") -> tuple[np.ndarray, dict, np.ndarray]:
    """Map setup corners and render a preview of the estimated tray boundary."""
    mapped, metrics = tham_chiếu_bốn_góc(empty, occupied, empty_corners, method)
    target_h, target_w = occupied.shape[:2]
    preview = occupied.copy()
    cv2.polylines(preview, [np.rint(mapped).astype(np.int32).reshape((-1, 1, 2))], True,
                  (0, 230, 255) if metrics["accepted"] else (0, 80, 255), 3, cv2.LINE_AA)
    for index, point in enumerate(np.rint(mapped).astype(np.int32)):
        cv2.circle(preview, tuple(point), max(6, target_w // 120), (0, 0, 255), -1, cv2.LINE_AA)
        cv2.putText(preview, ("TL", "TR", "BR", "BL")[index], tuple(point + (8, -8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2, cv2.LINE_AA)
    return mapped, metrics, preview

@router.post("/transfer-corners")
async def transfer_corners(
    empty_image: UploadFile = File(...),
    occupied_image: UploadFile = File(...),
    empty_corners_json: str = Form(...),
):
    try:
        empty = _decode_image(await empty_image.read(50 * 1024 * 1024 + 1), "Ảnh khay trống")
        occupied = _decode_image(await occupied_image.read(50 * 1024 * 1024 + 1), "Ảnh khay có vật")
        corners = _parse_corners(empty_corners_json, "Ảnh khay trống")
        mapped, metrics, preview = await run_in_threadpool(_transfer_corners, empty, occupied, corners,
            get_runtime_service().policy.get("localization", {}).get("method", "SIFT"))
        return {"accepted": metrics["accepted"], "occupied_corners": mapped.tolist(),
                "metrics": metrics, "occupied_overlay": _jpeg_data_url(preview)}
    except (ValueError, cv2.error) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/rectify-preview")
async def rectify_preview(
    empty_image: UploadFile = File(...),
    occupied_image: UploadFile = File(...),
    empty_corners_json: str = Form(...),
    occupied_corners_json: str = Form(...),
    camera_id: str = Form("browser-upload"),
):
    try:
        pair = await run_in_threadpool(_rectify_pair, await empty_image.read(50 * 1024 * 1024 + 1),
                             await occupied_image.read(50 * 1024 * 1024 + 1),
                             empty_corners_json, occupied_corners_json, camera_id)
        empty_rect, occupied_rect = pair[2], pair[3]
        return {"empty_rectified": _jpeg_data_url(empty_rect),
                "occupied_rectified": _jpeg_data_url(occupied_rect),
                "rectified_size_wh": [empty_rect.shape[1], empty_rect.shape[0]]}
    except (ValueError, cv2.error) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/run")
async def run_offline_setup(
    request: Request,
    empty_image: UploadFile = File(...),
    occupied_image: UploadFile = File(...),
    setup_id: str = Form(...),
    empty_corners_json: str = Form(...),
    occupied_corners_json: str = Form(...),
    pockets_json: str = Form(...),
    camera_id: str = Form("browser-upload"),
    frame_id: str | None = Form(None),
):
    started = perf_counter()
    try:
        tray_id = normalize_tray_id(setup_id)
        camera_id = normalize_tray_id(camera_id)
        frame_id = normalize_tray_id(frame_id) if frame_id else None
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    tray_key = tray_id_key(tray_id)
    claim_owner = uuid.uuid4().hex
    journal = get_runtime_service().journal
    setup_accepted = False
    with SETUP_ID_LOCK:
        existing = accepted_runs_for_tray(RUNS_DIR, tray_id)
        if existing or tray_key in PENDING_TRAY_IDS:
            suffix = f" (phiên {existing[0][:8]})" if existing else " (đang được setup)"
            raise HTTPException(status_code=409, detail=f"ID khay '{tray_id}' đã được dùng{suffix}. Hãy chọn ID khay khác.")
        try:
            journal.claim_profile(tray_key, claim_owner)
        except XungĐộtYêuCầu as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        PENDING_TRAY_IDS.add(tray_key)
    try:
        empty_bytes = await empty_image.read(50 * 1024 * 1024 + 1)
        occupied_bytes = await occupied_image.read(50 * 1024 * 1024 + 1)
        # Validate images and geometry before creating a persistent run folder.
        await run_in_threadpool(_rectify_pair, empty_bytes, occupied_bytes, empty_corners_json, occupied_corners_json, camera_id)
        pockets = json.loads(pockets_json)
        if not isinstance(pockets, list) or not pockets:
            raise ValueError("Cần tạo ít nhất một vùng hốc trước khi chạy.")
        run_id = uuid.uuid4().hex
        run_dir = RUNS_DIR / run_id
        temp_dir = RUNS_DIR / f"_input_{run_id}"
        temp_dir.mkdir(exist_ok=False)
        try:
            (temp_dir / "empty.jpg").write_bytes(empty_bytes)
            (temp_dir / "occupied.jpg").write_bytes(occupied_bytes)
            manifest = {
                "schema_version": "vision_setup_input.v1",
                "source_label": "browser_upload",
                "setup_id": tray_id,
                "images": {"empty": "empty.jpg", "occupied": "occupied.jpg"},
                "tray_corners_raw": {
                    "empty": json.loads(empty_corners_json),
                    "occupied": json.loads(occupied_corners_json),
                },
                "pockets": pockets,
                "camera_calibration": _camera_model(camera_id),
            }
            manifest_path = temp_dir / "manifest.json"
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            policy_path = REPOSITORY_ROOT / "config" / "các_mô_đun" / "kiểm_tra_theo_setup.json"
            observer = getattr(request.state, "on_setup_core_ready", None)
            if observer is not None:
                report = await run_in_threadpool(run_setup_pipeline, manifest_path, run_dir, policy_path,
                    on_core_ready=lambda core: observer({"inspection_id": run_id,
                        "request_id": request.state.setup_request_id, "report": core, "images": [],
                        "result_url": f"/vision-setup-runs/{run_id}/result.json"}))
            else:
                report = await run_in_threadpool(run_setup_pipeline, manifest_path, run_dir, policy_path)
        finally:
            for filename in ("empty.jpg", "occupied.jpg", "manifest.json"):
                (temp_dir / filename).unlink(missing_ok=True)
            temp_dir.rmdir()

        report["tray_id"] = tray_id
        if getattr(request.state, "setup_request_id", None):
            report["request_id"] = request.state.setup_request_id

        # Keep the original capture bytes and known corners as a clean reference;
        # the historical .jpg filename does not imply JPEG recompression.
        if report.get("setup_accepted") is True:
            reference_path = run_dir / "registration_reference.jpg"
            # Preserve original bytes, even if the original codec is PNG.
            reference_path.write_bytes(occupied_bytes)
            reference_bytes = reference_path.stat().st_size
            memory = report.get("memory_usage", {})
            disk = memory.setdefault("persistent_disk", {})
            disk["registration_reference_frame_bytes"] = reference_bytes
            disk["total_with_registration_frame_bytes"] = int(disk.get("total_bytes", 0) + reference_bytes)
            report["memory_usage"] = memory
            report["registration_reference"] = {
                "file": reference_path.name,
                "tray_corners_raw_tl_tr_br_bl": report["tray_corners_raw_tl_tr_br_bl"]["occupied"],
                "encoding": "ORIGINAL_SOURCE_BYTES", "sha256": hashlib.sha256(occupied_bytes).hexdigest(),
            }
            profile_path = run_dir / "setup_reference" / "setup.json"
            profile_manifest = json.loads(profile_path.read_text(encoding="utf-8"))
            profile_manifest["capture_context"] = {"camera_id": camera_id, "frame_id": frame_id,
                "source_kind": "UPLOAD_NOT_VERIFIED_CAMERA_CAPTURE"}
            profile_manifest["registration_reference"] = report["registration_reference"]
            from src.system.thị_giác_vận_hành.tệp_nguyên_tử import ghi_json
            ghi_json(profile_path, profile_manifest)
            report["profile_revision"] = hashlib.sha256((run_dir / "setup_reference" / "setup.json").read_bytes()).hexdigest()
            memory_path = run_dir / "setup_reference" / "memory.json"
            memory_path.write_text(json.dumps(memory, ensure_ascii=False, indent=2), encoding="utf-8")

        (run_dir / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        get_runtime_service().budget.account_setup(run_dir)
        setup_accepted = report.get("setup_accepted") is True
        if setup_accepted:
            journal.bind_sources(run_id, tray_key, report.get("source_hashes", {}))
        image_files = sorted(path for path in run_dir.rglob("*.png"))
        images = [{"name": path.relative_to(run_dir).as_posix(),
                   "url": f"/vision-setup-runs/{run_id}/{path.relative_to(run_dir).as_posix()}"}
                  for path in image_files]
        return {"success": True, "kind": "setup", "run_id": run_id, "report": report,
                "elapsed_ms": round((perf_counter() - started) * 1000, 1),
                "result_url": f"/vision-setup-runs/{run_id}/result.json", "images": images}
    except (ValueError, OSError, cv2.error, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    finally:
        journal.finish_profile(tray_key, claim_owner, setup_accepted)
        with SETUP_ID_LOCK:
            PENDING_TRAY_IDS.discard(tray_key)


@router.post("/reference-corners")
async def reference_setup_corners(
    run_id: str = Form(...),
    tray_id: str = Form(...),
    inspection_image: UploadFile = File(...),
):
    """Automatically map saved setup tray corners onto a new inspection image."""
    try:
        setup_root, report = _selected_profile(run_id, tray_id)
        report_path = setup_root / "result.json"
        reference_path = setup_root / "registration_reference.jpg"
        target_bytes = await inspection_image.read(50 * 1024 * 1024 + 1)
        target = _decode_image(target_bytes, "Ảnh kiểm tra")
        image_sha = hashlib.sha256(target_bytes).hexdigest()
        saved_hashes = report.get("source_hashes", {})
        for source_name, source_key in (("occupied_full", "occupied"), ("empty", "empty")):
            if saved_hashes.get(source_name) == image_sha:
                corners = _parse_corners(json.dumps(report["tray_corners_raw_tl_tr_br_bl"][source_key]), "Ảnh setup")
                preview = _tray_overlay(target, corners, "EXACT SAVED SETUP IMAGE / REPLAY")
                return {**_reference_upload_metadata(setup_root, tray_id, target_bytes, inspection_image.filename),
                        "accepted": True, "inspection_corners": corners.tolist(),
                        "metrics": {"method": "EXACT_SETUP_IMAGE_HASH", "reference_source": source_name,
                                    "matched_setup_run_id": setup_root.name, "setup_replay": True,
                                    "accepted": True, "rejection_reasons": []},
                        "memory_usage": report.get("memory_usage"),
                        "inspection_overlay": _jpeg_data_url(preview)}
        other_matches = [item for item in accepted_runs_for_source_hash(RUNS_DIR, image_sha)
                         if item["run_id"] != setup_root.name]
        if other_matches:
            match = other_matches[0]
            raise ValueError(f"Ảnh này thuộc setup khay '{match['tray_id']}' (phiên {match['run_id'][:8]}), không phải khay '{tray_id}' đang chọn.")
        reference_source = "saved_setup_capture"
        if reference_path.is_file():
            reference = _decode_image(reference_path.read_bytes(), "Ảnh tham chiếu setup")
            reference_corners = report["registration_reference"]["tray_corners_raw_tl_tr_br_bl"]
        else:
            raise ValueError("Profile cũ thiếu ảnh tham chiếu sạch; hãy tạo lại setup. Không dùng ảnh đã vẽ viền để ghép.")
        corners = _parse_corners(json.dumps(reference_corners), "Ảnh tham chiếu setup")
        mapped, metrics, preview = await run_in_threadpool(_transfer_corners, reference, target, corners,
            get_runtime_service().policy.get("localization", {}).get("method", "SIFT"))
        metrics["reference_source"] = reference_source
        return {**_reference_upload_metadata(setup_root, tray_id, target_bytes, inspection_image.filename),
                "accepted": metrics["accepted"], "inspection_corners": mapped.tolist(),
                "metrics": metrics, "memory_usage": report.get("memory_usage"),
                "inspection_overlay": _jpeg_data_url(preview)}
    except (ValueError, OSError, KeyError, cv2.error, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


def _setup_observer():
    from src.system.thị_giác_vận_hành.quan_sát_yêu_cầu import QuanSátYêuCầu
    from .tác_vụ_setup import chạy_tác_vụ_setup
    service = get_runtime_service()
    with RUNTIME_LOCK:
        if service.setup_observations is None:
            service.setup_observations = QuanSátYêuCầu(chạy_tác_vụ_setup, 1,
                service.policy["processing"]["max_pending"], **service.policy.get("observation", {}))
        return service.setup_observations


@router.post("/run/start", status_code=202)
async def start_observed_setup(
    empty_image: UploadFile = File(...), occupied_image: UploadFile = File(...),
    setup_id: str = Form(...), empty_corners_json: str = Form(...), occupied_corners_json: str = Form(...),
    pockets_json: str = Form(...), request_id: str | None = Form(None),
    camera_id: str = Form("browser-upload"), frame_id: str | None = Form(None),
):
    try:
        request_id = normalize_tray_id(request_id or uuid.uuid4().hex)
        setup_id, camera_id = normalize_tray_id(setup_id), normalize_tray_id(camera_id)
        frame_id = normalize_tray_id(frame_id) if frame_id else None
        limit = get_runtime_service().policy["input"]["max_upload_bytes"]
        empty, occupied = await empty_image.read(limit + 1), await occupied_image.read(limit + 1)
        if not empty or not occupied or max(len(empty), len(occupied)) > limit:
            raise ValueError("Ảnh setup rỗng hoặc vượt giới hạn upload.")
        _parse_corners(empty_corners_json, "Ảnh trống")
        _parse_corners(occupied_corners_json, "Ảnh có vật")
        polygons = json.loads(pockets_json)
        if not isinstance(polygons, list) or not polygons:
            raise ValueError("Cần ít nhất một ROI hốc.")
        digest = hashlib.sha256(empty)
        digest.update(occupied)
        digest.update(json.dumps({"setup_id": setup_id, "camera_id": camera_id, "frame_id": frame_id,
            "empty_corners": json.loads(empty_corners_json), "occupied_corners": json.loads(occupied_corners_json),
            "pockets": polygons}, sort_keys=True, allow_nan=False).encode())
        result = _setup_observer().start(request_id, digest.hexdigest(), {
            "source": occupied, "empty_source": empty, "request_id": request_id, "setup_id": setup_id,
            "empty_corners_json": empty_corners_json, "occupied_corners_json": occupied_corners_json,
            "pockets_json": pockets_json, "camera_id": camera_id, "frame_id": frame_id})
        from urllib.parse import quote
        return {**result, "status_url": "/api/vision-setup/setup-observations/" + quote(request_id, safe="")}
    except HàngĐợiĐầy as error:
        raise HTTPException(status_code=429, detail=str(error)) from error
    except XungĐộtYêuCầu as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except (ValueError, OSError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/setup-observations/{request_id}")
def observed_setup_status(request_id: str, include_core: bool = True):
    try:
        request_id = normalize_tray_id(request_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    state = _setup_observer().status(request_id, include_core)
    if state is None:
        raise HTTPException(status_code=404, detail="Trạng thái setup không còn trong RAM; kiểm tra danh sách profile đã lưu.")
    return state


@router.post("/inspect")
async def inspect_against_saved_setup(
    request: Request,
    run_id: str = Form(...),
    tray_id: str = Form(...),
    inspection_image: UploadFile | None = File(None),
    corners_json: str | None = Form(None),
    request_id: str | None = Form(None),
    profile_revision: str | None = Form(None),
    diagnostics: str = Form("background"),
    camera_id: str = Form("browser-upload"),
    frame_id: str | None = Form(None),
    input_token: str | None = Form(None),
):
    """Shared runtime; diagnostics run independently of the result response."""
    started = perf_counter()
    try:
        setup_root, _ = _selected_profile(run_id, tray_id)
        service = get_runtime_service()
        if input_token:
            source_bytes, source_name = service.inputs.get(input_token, setup_root.name, tray_id)
        elif inspection_image is not None:
            source_bytes = await inspection_image.read(50 * 1024 * 1024 + 1)
            source_name = inspection_image.filename
        else:
            raise ValueError("Cần ảnh kiểm tra hoặc input_token còn hiệu lực.")
        corners = _parse_corners(corners_json, "Ảnh kiểm tra") if corners_json else None
        payload = await run_in_threadpool(service.inspect, setup_root, tray_id, source_bytes,
            corners, source_name, request_id, profile_revision, diagnostics, camera_id, frame_id)
        payload["elapsed_ms"] = round((perf_counter() - started) * 1000, 1)
        request_started = getattr(request.state, "vision_started", None)
        if request_started is not None:
            payload["http_to_response_ms"] = round((perf_counter() - request_started) * 1000, 1)
        return payload
    except HàngĐợiĐầy as error:
        raise HTTPException(status_code=429, detail=str(error), headers={"Retry-After": "2"}) from error
    except XungĐộtYêuCầu as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except HếtHạnXửLý as error:
        raise HTTPException(status_code=504, detail=str(error)) from error
    except (ValueError, OSError, cv2.error, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/runtime-metrics")
def runtime_metrics():
    return get_runtime_service().metrics()


@router.post("/inspect/start", status_code=202)
async def start_observed_inspection(
    run_id: str = Form(...), tray_id: str = Form(...),
    inspection_image: UploadFile | None = File(None), input_token: str | None = Form(None),
    corners_json: str | None = Form(None), request_id: str | None = Form(None),
    profile_revision: str | None = Form(None), diagnostics: str = Form("background"),
    camera_id: str = Form("browser-upload"), frame_id: str | None = Form(None),
):
    try:
        root, _ = _selected_profile(run_id, tray_id)
        service = get_runtime_service()
        if input_token:
            source, source_name = service.inputs.get(input_token, root.name, tray_id)
        elif inspection_image is not None:
            source = await inspection_image.read(service.policy["input"]["max_upload_bytes"] + 1)
            source_name = inspection_image.filename
        else:
            raise ValueError("Cần ảnh kiểm tra hoặc token ảnh hợp lệ.")
        corners = _parse_corners(corners_json, "Ảnh kiểm tra") if corners_json else None
        response = service.start_inspection(setup_root=root, tray_id=tray_id, source=source,
            source_name=source_name, corners=corners, request_id=request_id, profile_revision=profile_revision,
            diagnostics=diagnostics, camera_id=camera_id, frame_id=frame_id)
        from urllib.parse import quote
        return {**response, "status_url": "/api/vision-setup/observations/" + quote(response["request_id"], safe=""),
                "poll_after_ms": 150}
    except HàngĐợiĐầy as error:
        raise HTTPException(status_code=429, detail=str(error)) from error
    except XungĐộtYêuCầu as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except (ValueError, OSError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/observations/{request_id}")
def observed_inspection_status(request_id: str, include_core: bool = True):
    try:
        request_id = normalize_tray_id(request_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    service = get_runtime_service()
    state = service.observations.status(request_id, include_core)
    if state is not None:
        return state
    durable = service.journal.status(request_id)
    if durable and durable["state"] == "COMPLETED":
        payload = durable["result"]
        return {"request_id": request_id, "core": {"status": "READY", **({"result": payload} if include_core else {})},
                "auxiliary": {"status": "COMPLETED", "evidence_saved": True,
                    "result_url": payload["result_url"], "diagnostics_status_url": payload.get("diagnostics_status_url"),
                    "core_preview_url": payload["result_url"].replace("result.json", "core_preview.json"),
                    "ai_shadow_url": payload["result_url"].replace("result.json", "ai_shadow.json")}}
    if durable:
        return {"request_id": request_id, "core": {"status": durable["state"], "result": None},
                "auxiliary": {"status": "RECOVERY_REQUIRED" if durable["state"] == "RUNNING" else durable["state"]}}
    raise HTTPException(status_code=404, detail="Yêu cầu quan sát không còn trong bộ nhớ và chưa có kết quả lưu.")


@router.get("/requests/{request_id}")
def runtime_request_status(request_id: str):
    try:
        request_id = normalize_tray_id(request_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    state = get_runtime_service().journal.status(request_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy yêu cầu.")
    return state


@router.post("/client-timing")
def client_timing(payload: dict):
    allowed = {"browser_wait_ms", "browser_render_ms", "browser_total_ms"}
    stages = {key: value for key, value in payload.items() if key in allowed}
    if not stages or any(not isinstance(v, (int, float)) or isinstance(v, bool)
                         or not np.isfinite(v) or not 0 <= v <= 3600000 for v in stages.values()):
        raise HTTPException(status_code=400, detail="Timing không hợp lệ.")
    get_runtime_service().telemetry.add(stages)
    return {"success": True}


operation_router.add_api_route("/inspect-profile", inspect_against_saved_setup, methods=["POST"])


@operation_router.post("/profile-transaction")
async def profile_transaction(
    run_id: str = Form(...), tray_id: str = Form(...), action: str = Form(...), pocket_id: str = Form(...),
    before_image: UploadFile = File(...), after_image: UploadFile = File(...),
    before_corners_json: str | None = Form(None), after_corners_json: str | None = Form(None),
    request_id: str | None = Form(None), profile_revision: str | None = Form(None),
    operator_id: str | None = Form(None), camera_id: str = Form("browser-upload"), frame_id: str | None = Form(None),
):
    try:
        root, _ = _selected_profile(run_id, tray_id)
        before = await before_image.read(50 * 1024 * 1024 + 1)
        after = await after_image.read(50 * 1024 * 1024 + 1)
        before_corners = _parse_corners(before_corners_json, "Ảnh trước") if before_corners_json else None
        after_corners = _parse_corners(after_corners_json, "Ảnh sau") if after_corners_json else None
        return await run_in_threadpool(get_runtime_service().transaction, root, tray_id, action, pocket_id,
            before, after, before_corners, after_corners, request_id, profile_revision, operator_id, camera_id, frame_id)
    except HàngĐợiĐầy as error:
        raise HTTPException(status_code=429, detail=str(error)) from error
    except XungĐộtYêuCầu as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except HếtHạnXửLý as error:
        raise HTTPException(status_code=504, detail=str(error)) from error
    except (ValueError, OSError, cv2.error, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
