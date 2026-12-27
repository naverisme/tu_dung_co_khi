"""Profile-based inspection API with explicitly separate legacy diagnostics."""

from typing import Optional
from contextlib import asynccontextmanager
import os
import json
import cv2
import numpy as np
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Request
from time import perf_counter
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

from src.system.app.pipeline_service import PipelineService
from src.system.app.vision_setup_routes import (
    RUNS_DIR, router as vision_setup_router, operation_router,
    inspect_against_saved_setup, profile_transaction, close_runtime_services,
)
from src.system.app.vision_setup_identity import accepted_runs_for_tray
from src.core.audit_engine import AuditCoreEngine
from src.core.types import InspectionRequest, OperatorContext
from src.core.vision_model import (
    ImageQualityGate, SlotPlacementInspector, BaselineObjectExtractor, derive_inner_rim_contours_from_colored_floor,
    slot_geometry_from_rim,
)
from src.ai_vision.inspection.adaptive_segmenter import AdaptiveSegmenter
from src.system.app.thành_phần_cũ import ThànhPhầnTrìHoãn
from src.vision_v2.api import router as v2_quantity_router
from src.vision_v2.sim_api import router as v2_sim_router

core_engine = ThànhPhầnTrìHoãn(AuditCoreEngine)


@asynccontextmanager
async def lifespan(application):
    try:
        yield
    finally:
        close_runtime_services()

app = FastAPI(
    title="Quan sát xử lý ảnh",
    description="Setup, kiểm tra profile và quan sát kết quả lõi độc lập với tác vụ phụ.",
    version="3.1.0",
    lifespan=lifespan,
)

def resolve_cors_settings() -> dict:
    """Resolve CORS options while preventing wildcard origins with credentials."""
    raw_origins = os.environ.get("CORS_ALLOWED_ORIGINS", "").strip()
    if raw_origins:
        origins = [item.strip() for item in raw_origins.split(",") if item.strip()]
    else:
        origins = ["http://127.0.0.1:8000", "http://localhost:8000"]
    want_credentials = os.environ.get("CORS_ALLOW_CREDENTIALS", "false").strip().lower() == "true"
    allow_credentials = False if "*" in origins else want_credentials
    return {
        "allow_origins": origins,
        "allow_credentials": allow_credentials,
        "allow_methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization", "X-Request-ID"],
    }


app.add_middleware(CORSMiddleware, **resolve_cors_settings())

pipeline_service = ThànhPhầnTrìHoãn(PipelineService)

# Đường dẫn thư mục
BASE_DIR = os.path.dirname(__file__)
STATIC_DIR = os.path.join(BASE_DIR, "static")
EVIDENCE_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "..", "..", "data", "evidence"))
REAL_SAMPLES_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "..", "..", "data", "photorealistic_test_suite"))
REAL_SAMPLES_ALT_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "..", "..", "data", "real_samples"))

os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(EVIDENCE_DIR, exist_ok=True)

# Mount thư mục tĩnh
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/data/evidence", StaticFiles(directory=EVIDENCE_DIR), name="evidence")
app.mount("/vision-setup-runs", StaticFiles(directory=RUNS_DIR), name="vision-setup-runs")
app.include_router(vision_setup_router)
app.include_router(operation_router)
app.include_router(v2_quantity_router)
app.include_router(v2_sim_router)


@app.middleware("http")
async def trace_vision_request(request: Request, call_next):
    request.state.vision_started = perf_counter()
    response = await call_next(request)
    response.headers["X-Vision-Server-Ms"] = f"{(perf_counter() - request.state.vision_started) * 1000:.1f}"
    response.headers["X-Vision-Algorithm"] = "profile_core_2026_10_10_sw5"
    return response


if os.path.exists(REAL_SAMPLES_DIR):
    app.mount("/data/photorealistic_test_suite", StaticFiles(directory=REAL_SAMPLES_DIR), name="photorealistic_test_suite")
if os.path.exists(REAL_SAMPLES_ALT_DIR):
    app.mount("/data/real_samples", StaticFiles(directory=REAL_SAMPLES_ALT_DIR), name="real_samples")

# Danh sách người dùng hệ thống (có ID, có Tên theo chuẩn xưởng cơ khí)
SYSTEM_USERS = [
    {"user_id": "EMP_042", "user_name": "Nguyễn Văn An", "role": "Kỹ sư Trưởng Vận Hành CNC", "department": "Xưởng Tiện - Phay"},
    {"user_id": "EMP_017", "user_name": "Trần Thị Mai", "role": "Kỹ thuật viên Bảo Trì Khuôn", "department": "Tổ Bảo Trì Cơ Khí"},
    {"user_id": "EMP_089", "user_name": "Lê Hoàng Long", "role": "Thợ Cơ Khí Bậc 5/7", "department": "Xưởng Lắp Ráp & Hiệu Chỉnh"},
    {"user_id": "EMP_105", "user_name": "Phạm Quốc Tuấn", "role": "Chuyên Viên Kiểm Soát Chất Lượng (QC)", "department": "Phòng Quản Lý Chất Lượng"}
]


@app.get("/", response_class=HTMLResponse)
async def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "vision_setup.html"))


@app.get("/legacy-observatory", response_class=HTMLResponse)
async def serve_legacy_observatory():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Smart Vision Carousel UI Loading... Vui lòng tạo index.html</h1>"


@app.get("/vision-setup", response_class=HTMLResponse)
async def serve_vision_setup():
    return FileResponse(os.path.join(STATIC_DIR, "vision_setup.html"))

@app.get("/v2-quantity", response_class=HTMLResponse)
async def serve_v2_quantity():
    return FileResponse(os.path.join(STATIC_DIR, "v2_quantity.html"))


@app.get("/api/system/state")
def get_system_state():
    """Lấy toàn bộ trạng thái cấu hình khung, khay, dao cụ và danh sách mẫu ảnh thực tế."""
    frames = pipeline_service.db.get_all_frames()
    catalog = pipeline_service.db.get_registered_catalog()
    stats = pipeline_service.db.get_stats()
    telemetry = pipeline_service.modbus.get_telemetry_state()

    # Quét danh sách ảnh thực tế từ photorealistic_test_suite, real_samples và data/evidence
    real_sample_files = []

    if os.path.exists(EVIDENCE_DIR):
        for fn in sorted(os.listdir(EVIDENCE_DIR), reverse=True):
            if fn.endswith((".jpg", ".png")) and not fn.startswith("debug_") and not fn.startswith("w"):
                real_sample_files.append({
                    "id": fn,
                    "filename": fn,
                    "path": f"data/evidence/{fn}",
                    "group": "Workshop Evidence (Ảnh Chụp Buồng Tủ Xưởng Thật)"
                })

    if os.path.exists(REAL_SAMPLES_DIR):
        for fn in sorted(os.listdir(REAL_SAMPLES_DIR)):
            if fn.endswith((".jpg", ".png")) and not fn.startswith("annotated"):
                real_sample_files.append({
                    "id": fn,
                    "filename": fn,
                    "path": f"data/photorealistic_test_suite/{fn}",
                    "group": "Photorealistic Suite (60° Buồng Tủ)"
                })

    if os.path.exists(REAL_SAMPLES_ALT_DIR):
        for fn in sorted(os.listdir(REAL_SAMPLES_ALT_DIR)):
            if (
                fn.endswith((".jpg", ".png"))
                and not fn.startswith("roi")
                and not fn.startswith("test")
                and not fn.startswith("crop_")
                and not fn.startswith("wrench_")
            ):
                real_sample_files.append({
                    "id": fn,
                    "filename": fn,
                    "path": f"data/real_samples/{fn}",
                    "group": "Real Workshop Captures (Khay Thao Tác Thực)"
                })

    # Danh mục ảnh mẫu dao cụ thực tế cho Bước 1.3
    tool_sample_files = []
    crops_dir = os.path.join(REAL_SAMPLES_ALT_DIR, "crops")
    if os.path.exists(crops_dir):
        for fn in sorted(os.listdir(crops_dir)):
            if fn.endswith((".jpg", ".png")):
                tool_sample_files.append({
                    "id": fn,
                    "filename": fn,
                    "path": f"data/real_samples/crops/{fn}",
                    "name": f"Mẫu Cờ Lê Chuẩn ({fn})"
                })
    for single, name in [
        ("crop_single_wrench.png", "Mẫu Cờ Lê Đơn Chuẩn (crop_single_wrench.png)"),
        ("wrench_1_full.png", "Mẫu Thân Cờ Lê Đầy Đủ (wrench_1_full.png)")
    ]:
        if os.path.exists(os.path.join(REAL_SAMPLES_ALT_DIR, single)):
            tool_sample_files.append({
                "id": single,
                "filename": single,
                "path": f"data/real_samples/{single}",
                "name": name
            })

    # Lấy danh sách khay thuộc các khung
    all_trays = []
    for fr in frames:
        f_trays = pipeline_service.db.get_trays_by_frame(fr["frame_id"])
        all_trays.extend(f_trays)

    return {
        "frames": frames,
        "trays": all_trays,
        "registered_tools_count": len(catalog),
        "catalog": catalog,
        "stats": stats,
        "telemetry": telemetry,
        "users": SYSTEM_USERS,
        "real_samples": real_sample_files,
        "tool_samples": tool_sample_files,
        "calibrations": pipeline_service.calibrations
    }


@app.post("/api/setup/save-tray")
async def save_tray_config(
    frame_id: str = Form(...),
    frame_name: str = Form(...),
    shelf_level: int = Form(1),
    tray_id: str = Form(...),
    tray_name: str = Form(...),
    slot_count: int = Form(6),
    orientation: str = Form("vertical"),
    corners_json: Optional[str] = Form(None),
    custom_slots_json: Optional[str] = Form("[]")
):
    """Bước 1.1: Khởi tạo/Cập nhật Khung & Khay trong CSDL (Hỗ trợ Hốc Dọc mặc định, Hốc Ngang & Hốc Tự Do)."""
    try:
        corners_list = []
        if corners_json:
            try:
                parsed = json.loads(corners_json)
                if isinstance(parsed, list) and len(parsed) == 4:
                    corners_list = parsed
            except Exception:
                pass

        with pipeline_service.db._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO frames (frame_id, shelf_level, name, relative_tray_layout)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(frame_id) DO UPDATE SET
                shelf_level=excluded.shelf_level,
                name=excluded.name,
                relative_tray_layout=excluded.relative_tray_layout;
            """, (frame_id, shelf_level, frame_name, corners_json or "[]"))

            cur.execute("""
            INSERT INTO trays (tray_id, frame_id, position_in_frame, slot_count, profile_json_path, corners_json, orientation, custom_slots_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(tray_id) DO UPDATE SET
                frame_id=excluded.frame_id,
                slot_count=excluded.slot_count,
                profile_json_path=excluded.profile_json_path,
                corners_json=excluded.corners_json,
                orientation=excluded.orientation,
                custom_slots_json=excluded.custom_slots_json;
            """, (tray_id, frame_id, 1, slot_count, f"configs/{tray_id}.json", corners_json or "[]", orientation, custom_slots_json or "[]"))
            conn.commit()

        # Cập nhật cache calibrations & file config/tray_calibration.json nếu có 4 điểm
        if corners_list:
            pipeline_service.calibrations[tray_id] = corners_list
            pipeline_service.calibrations[frame_id] = corners_list
            calib_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "config", "tray_calibration.json"))
            if os.path.exists(calib_file):
                try:
                    with open(calib_file, "r", encoding="utf-8") as f:
                        cfg_data = json.load(f)
                    if "calibrations" not in cfg_data:
                        cfg_data["calibrations"] = {}
                    cfg_data["calibrations"][tray_id] = corners_list
                    cfg_data["calibrations"][frame_id] = corners_list
                    with open(calib_file, "w", encoding="utf-8") as f:
                        json.dump(cfg_data, f, indent=2, ensure_ascii=False)
                except Exception:
                    pass

        return {
            "success": True,
            "message": f"Đã lưu thành công cấu hình Khung '{frame_name}' và Khay '{tray_name}' (ID: {tray_id}, {slot_count} hốc, Hướng: {orientation})!",
            "frame_id": frame_id,
            "tray_id": tray_id,
            "slot_count": slot_count,
            "orientation": orientation,
            "corners": corners_list
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/setup/assign-slot")
async def assign_slot(
    tool_uid: str = Form(...),
    tray_id: str = Form(...),
    slot_index: int = Form(...)
):
    """Bước 1.4: Gán dụng cụ vào hốc rãnh cụ thể của khay."""
    try:
        with pipeline_service.db._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
            UPDATE tool_instances 
            SET current_tray_id = ?, current_slot_index = ?
            WHERE tool_uid = ?
            """, (tray_id, slot_index, tool_uid))
            conn.commit()

        return {
            "success": True,
            "tool_uid": tool_uid,
            "tray_id": tray_id,
            "slot_index": slot_index,
            "message": f"Đã gán thành công dao cụ {tool_uid} vào Hốc #{slot_index + 1} của Khay {tray_id}."
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/setup/delete-tool")
async def delete_tool(
    tool_uid: Optional[str] = Form(None),
    tray_id: Optional[str] = Form(None),
    slot_index: Optional[int] = Form(None)
):
    """Xóa mẫu dao cụ chuẩn khỏi CSDL."""
    try:
        if tool_uid:
            pipeline_service.db.delete_tool_instance(tool_uid)
            return {"success": True, "message": f"Đã xóa thành công mẫu dao cụ '{tool_uid}'."}
        elif tray_id and slot_index is not None:
            pipeline_service.db.delete_tool_by_slot(tray_id, slot_index)
            return {"success": True, "message": f"Đã xóa mẫu dao cụ tại Hốc #{slot_index + 1} của Khay '{tray_id}'."}
        else:
            raise HTTPException(status_code=400, detail="Thiếu tham số tool_uid hoặc tray_id + slot_index!")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/setup/clear-all-tools")
async def clear_all_tools(tray_id: Optional[str] = Form(None)):
    """Xóa toàn bộ mẫu dao cụ chuẩn khỏi CSDL."""
    try:
        deleted = pipeline_service.db.clear_all_tools(tray_id=tray_id)
        msg = f"Đã xóa toàn bộ {deleted} mẫu dao cụ của Khay '{tray_id}'!" if tray_id else f"Đã xóa sạch toàn bộ {deleted} mẫu dao cụ trong toàn bộ hệ thống!"
        return {"success": True, "message": msg, "deleted_count": deleted}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/setup/calibrate-preview")
async def calibrate_preview(
    image: Optional[UploadFile] = File(None),
    sample_path: Optional[str] = Form(None),
    corners_json: str = Form(...)
):
    """Bước 1.2: Nắn phẳng xem trước 2D Top-Down từ 4 điểm góc."""
    try:
        corners = json.loads(corners_json)
        img_bgr = None
        if image:
            content = await image.read()
            nparr = np.frombuffer(content, np.uint8)
            img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        elif sample_path:
            full_p = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path))
            if os.path.exists(full_p):
                img_bgr = cv2.imread(full_p)

        if img_bgr is None:
            raise HTTPException(status_code=400, detail="Không thể nạp ảnh để hiệu chuẩn!")

        res = pipeline_service.preview_calibration_warp(img_bgr, corners)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/setup/auto-detect-pockets")
async def auto_detect_pockets(
    image: Optional[UploadFile] = File(None),
    sample_path: Optional[str] = Form(None),
    corners_json: Optional[str] = Form(None),
    tray_id: Optional[str] = Form(None),
    min_area: int = Form(800)
):
    """Tự động phát hiện các hốc rãnh bất kỳ (Auto-Cavity Discovery) từ ảnh khay 2D."""
    try:
        img_bgr = None
        if image:
            content = await image.read()
            nparr = np.frombuffer(content, np.uint8)
            img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        elif sample_path:
            full_p = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path))
            if os.path.exists(full_p):
                img_bgr = cv2.imread(full_p)

        if img_bgr is None:
            raise HTTPException(status_code=400, detail="Không thể nạp ảnh để quét hốc!")

        corners = None
        if corners_json:
            try:
                corners = json.loads(corners_json)
            except Exception:
                corners = None

        applied_corners = pipeline_service.resolve_corners(tray_id=tray_id or "khay_co_le_8_19mm", custom_corners=corners)
        warped_bgr, _, _ = pipeline_service.locator.warp_perspective(img_bgr, applied_corners)
        pockets = pipeline_service.auto_detect_pockets(warped_bgr, min_area=min_area)

        return {
            "success": True,
            "detected_count": len(pockets),
            "pockets": pockets,
            "rectified_image": pipeline_service.encode_image_base64(warped_bgr)
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/setup/register-tool")
async def register_tool(
    tool_image: Optional[UploadFile] = File(None),
    tool_image_base64: Optional[str] = Form(None),
    sample_path: Optional[str] = Form(None),
    tool_uid: str = Form(...),
    model_name: str = Form(...),
    frame_id: str = Form("FR_01"),
    tray_id: str = Form("khay_co_le_8_19mm"),
    slot_index: int = Form(0),
    nominal_size_mm: float = Form(0.0)
):
    """Bước 1.3: Trích xuất vector đặc trưng AI 576-D thật và đăng ký dao cụ."""
    try:
        img_bgr = None
        if tool_image:
            content = await tool_image.read()
            nparr = np.frombuffer(content, np.uint8)
            img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        elif tool_image_base64:
            img_bgr = pipeline_service.decode_base64_image(tool_image_base64)
        elif sample_path:
            full_p = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path))
            if os.path.exists(full_p):
                img_bgr = cv2.imread(full_p)

        if img_bgr is None:
            raise HTTPException(status_code=400, detail="Không thể đọc ảnh dao cụ mẫu!")

        res = pipeline_service.register_tool_with_ai_vector(
            tool_img_bgr=img_bgr,
            tool_uid=tool_uid,
            model_name=model_name,
            frame_id=frame_id,
            tray_id=tray_id,
            slot_index=slot_index,
            nominal_size_mm=nominal_size_mm
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/setup/register-slot-master")
async def register_slot_master(
    image: Optional[UploadFile] = File(None),
    sample_path: Optional[str] = Form(None),
    tray_id: str = Form(...),
    slot_index: int = Form(...),
    tool_uid: str = Form(...),
    model_name: str = Form(...),
    nominal_size_mm: float = Form(0.0),
    corners_json: Optional[str] = Form(None),
    orientation: Optional[str] = Form(None),
    custom_bbox_json: Optional[str] = Form(None)
):
    """Bước 1.3b: Đăng ký Master Vector trực tiếp từ hốc khay thực tế (In-Situ Tool Registration)."""
    try:
        img_bgr = None
        if image:
            content = await image.read()
            nparr = np.frombuffer(content, np.uint8)
            img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        elif sample_path:
            full_p = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path))
            if os.path.exists(full_p):
                img_bgr = cv2.imread(full_p)

        if img_bgr is None:
            raise HTTPException(status_code=400, detail="Không thể đọc ảnh khay thực tế để cắt mẫu hốc!")

        corners = None
        if corners_json:
            try:
                corners = json.loads(corners_json)
            except Exception:
                corners = None

        custom_bbox = None
        if custom_bbox_json:
            try:
                custom_bbox = json.loads(custom_bbox_json)
            except Exception:
                custom_bbox = None

        tray_meta = pipeline_service.db.get_tray(tray_id)
        if not orientation and tray_meta:
            orientation = tray_meta.get("orientation", "vertical")

        res = pipeline_service.register_slot_master(
            raw_tray_img_bgr=img_bgr,
            tray_id=tray_id,
            slot_index=slot_index,
            tool_uid=tool_uid,
            model_name=model_name,
            nominal_size_mm=nominal_size_mm,
            corners=corners,
            orientation=orientation or "vertical",
            custom_bbox=custom_bbox
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/setup/register-full-tray")
async def register_full_tray(
    image: Optional[UploadFile] = File(None),
    sample_path: Optional[str] = Form(None),
    tray_id: str = Form("khay_co_le_8_19mm"),
    corners_json: str = Form(...),
    orientation: str = Form("vertical"),
    slot_count: int = Form(6),
    custom_slots_json: Optional[str] = Form("[]")
):
    """Đăng ký Mẫu Chuẩn (Ground Truth) hàng loạt cho tất cả các hốc từ ảnh khay đầy đủ."""
    try:
        img_bgr = None
        if image:
            content = await image.read()
            nparr = np.frombuffer(content, np.uint8)
            img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        elif sample_path:
            full_p = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path))
            if os.path.exists(full_p):
                img_bgr = cv2.imread(full_p)

        if img_bgr is None:
            raise HTTPException(status_code=400, detail="Không thể nạp ảnh khay đầy đủ để đăng ký mẫu!")

        corners = json.loads(corners_json)
        custom_slots = json.loads(custom_slots_json) if custom_slots_json else []

        results = pipeline_service.register_all_slots_from_full_tray(
            raw_tray_img_bgr=img_bgr,
            tray_id=tray_id,
            corners=corners,
            orientation=orientation,
            slot_count=slot_count,
            custom_slots=custom_slots
        )

        return {
            "success": True,
            "registered_count": len(results),
            "slots": results
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/setup/clear-catalog")
async def clear_catalog(tray_id: Optional[str] = Form("khay_co_le_8_19mm")):
    """Xóa mẫu chuẩn trong phiên làm việc để làm lại từ đầu."""
    try:
        pipeline_service.db.delete_tools_by_tray(tray_id)
        return {"success": True, "message": "Đã làm mới danh mục mẫu chuẩn."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/setup/get-master-slots")
def get_master_slots(tray_id: Optional[str] = "khay_co_le_8_19mm"):
    """Lấy danh sách mẫu chuẩn đã đăng ký cho khay để render ma trận."""
    catalog = pipeline_service.db.get_registered_catalog(tray_id=tray_id)
    slots = []
    for tool_uid, t in catalog.items():
        s_idx = t.get("slot_index", 0)
        geo = t.get("geometry") or {}
        slots.append({
            "slot_index": s_idx,
            "tool_uid": tool_uid,
            "model_name": t.get("name", "Dụng Cụ Mẫu"),
            "nominal_size_mm": t.get("nominal_size", 0.0),
            "geometric_ground_truth": geo,
            "embedding_dimension": len(t.get("embedding") or []),
            "crop_base64": ""
        })
    slots.sort(key=lambda s: s["slot_index"])
    return {"success": True, "slots": slots}




@app.post("/api/audit/core-process")
async def audit_core_process(
    request: Request,
    image: Optional[UploadFile] = File(None),
    sample_path: Optional[str] = Form(None),
    tray_id: str = Form("khay_co_le_8_19mm"),
    user_id: str = Form("EMP_042"),
    user_name: str = Form("Nguyễn Văn An"),
    action_intent: str = Form("AUDIT"),
    corners_json: Optional[str] = Form(None),
    custom_slots_json: Optional[str] = Form(None),
    orientation: Optional[str] = Form("vertical"),
    expected_slot_count: Optional[int] = Form(None),
    profile_run_id: Optional[str] = Form(None),
    request_id: Optional[str] = Form(None),
    profile_revision: Optional[str] = Form(None),
    legacy_test_mode: bool = Form(False),
):
    """Gọi trực tiếp Bộ Lõi Xử Lý Xác Định Độc Lập (Headless Core Engine)."""
    if not legacy_test_mode:
        if not profile_run_id:
            runs = accepted_runs_for_tray(RUNS_DIR, tray_id)
            if len(runs) != 1:
                raise HTTPException(status_code=409, detail="Cần profile_run_id của setup ảnh mới. Đường legacy chỉ dùng khi bật legacy_test_mode; không tự dùng tọa độ mẫu.")
            profile_run_id = runs[0]
        return await inspect_against_saved_setup(request, profile_run_id, tray_id, image,
            corners_json, request_id, profile_revision, "none", "browser-upload", None, None)
    try:
        corners = json.loads(corners_json) if corners_json else None
        custom_slots = json.loads(custom_slots_json) if custom_slots_json else None
        img_bgr = None
        if image:
            c = await image.read()
            img_bgr = cv2.imdecode(np.frombuffer(c, np.uint8), cv2.IMREAD_COLOR)
        elif sample_path:
            full_p = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path))
            if os.path.exists(full_p):
                img_bgr = cv2.imread(full_p)

        if img_bgr is None:
            raise HTTPException(status_code=400, detail="Không thể nạp ảnh để kiểm định lõi!")

        req = InspectionRequest(
            raw_image_bgr=img_bgr,
            tray_id=tray_id,
            operator=OperatorContext(user_id=user_id, user_name=user_name, action_intent=action_intent),
            custom_corners=corners,
            custom_slots=custom_slots,
            orientation=orientation,
            expected_slot_count=expected_slot_count
        )

        res = core_engine.process(req)
        # Đồng bộ thanh ghi Modbus
        # Explicit legacy diagnostics must never authorize a real PLC.
        if pipeline_service.modbus.simulate:
            pipeline_service.modbus.write_audit_result(res)

        return {
            "success": True,
            "verdict": res.verdict.value,
            "violation_severity": res.violation_severity.value,
            "modbus_close_door_allowed": res.modbus_close_door_allowed,
            "carousel_rotation_allowed": res.carousel_rotation_allowed,
            "modbus_error_code": res.modbus_error_code,
            "nominal_capacity": res.nominal_capacity,
            "detected_occupied": res.detected_occupied,
            "detected_vacant": res.detected_vacant,
            "invalid_count": res.invalid_count,
            "status_message": res.status_message,
            "execution_time_ms": res.execution_time_ms,
            "forensic_logs": [
                {
                    "ticket_id": f.ticket_id,
                    "user_id": f.user_id,
                    "user_name": f.user_name,
                    "slot_index": f.slot_index,
                    "violation_code": f.violation_code,
                    "violation_name": f.violation_name,
                    "severity": f.severity.value,
                    "description": f.description,
                    "tail_exposed_ratio": f.tail_exposed_ratio,
                    "measured_length_px": f.measured_length_px,
                    "geometric_similarity": f.geometric_similarity,
                    "ai_similarity": f.ai_similarity,
                    "tilt_angle_deg": f.tilt_angle_deg,
                    "after_photo_url": f.after_photo_url,
                    "timestamp": f.timestamp
                }
                for f in res.forensic_logs
            ],
            "slots_detail": [
                {
                    "slot_index": s.slot_index,
                    "expected_sku": s.expected_sku,
                    "state": s.state.value,
                    "verdict": s.slot_verdict.value,
                    "error_message": s.error_message,
                    "exposed_ratio": s.color_metrics.exposed_ratio,
                    "is_empty": s.color_metrics.is_empty,
                    "tail_exposed_ratio": s.color_metrics.tail_exposed_ratio,
                    "matched_sku": s.identity_metrics.matched_sku if s.identity_metrics else None,
                    "similarity_score": s.identity_metrics.similarity_score if s.identity_metrics else 0.0,
                    "geometric_similarity": s.identity_metrics.geometric_similarity if s.identity_metrics else 0.0,
                    "ai_similarity": s.identity_metrics.ai_similarity if s.identity_metrics else 0.0,
                }
                for s in res.slots_detail
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/audit/deep-telemetry")
async def audit_deep_telemetry(
    image: Optional[UploadFile] = File(None),
    reference_image: Optional[UploadFile] = File(None),
    sample_path: Optional[str] = Form(None),
    tray_id: str = Form("khay_co_le_8_19mm"),
    user_id: str = Form("EMP_042"),
    user_name: str = Form("Nguyễn Văn An"),
    corners_json: Optional[str] = Form(None),
    custom_slots_json: Optional[str] = Form(None),
    orientation: Optional[str] = Form("vertical"),
    expected_slot_count: Optional[int] = Form(None),
    rim_contours_json: Optional[str] = Form(None)
):
    """Phòng Mổ Viễn Trắc Chuyên Sâu (Deep Telemetry Dissection 5 Tầng)."""
    try:
        corners = json.loads(corners_json) if corners_json else None
        custom_slots = json.loads(custom_slots_json) if custom_slots_json else None
        img_bgr = None
        sample_fn = "uploaded_image.jpg"
        if image:
            c = await image.read()
            img_bgr = cv2.imdecode(np.frombuffer(c, np.uint8), cv2.IMREAD_COLOR)
        elif sample_path:
            full_p = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path))
            if os.path.exists(full_p):
                img_bgr = cv2.imread(full_p)
                sample_fn = os.path.basename(sample_path)

        if img_bgr is None:
            raise HTTPException(status_code=400, detail="Không thể nạp ảnh để mổ xẻ viễn trắc!")

        reference_bgr = None
        if reference_image:
            raw_reference = await reference_image.read()
            reference_bgr = cv2.imdecode(np.frombuffer(raw_reference, np.uint8), cv2.IMREAD_COLOR)
            if reference_bgr is None:
                raise HTTPException(status_code=400, detail="Không thể nạp ảnh baseline khay trống!")
            if reference_bgr.shape != img_bgr.shape:
                raise HTTPException(
                    status_code=400,
                    detail="Ảnh baseline phải có cùng độ phân giải với ảnh kiểm định để dùng chung hiệu chuẩn 4 điểm."
                )

        # 1. Tầng 1: Nắn phẳng Homography 2D
        resolved_corners = core_engine.resolve_corners(tray_id=tray_id, custom_corners=corners, sample_filename=sample_fn)
        warped_bgr, homography_matrix, _ = core_engine.locator.warp_perspective(img_bgr, resolved_corners)
        reference_warped = None
        if reference_bgr is not None:
            reference_warped, _, _ = core_engine.locator.warp_perspective(reference_bgr, resolved_corners)
        h_w, w_w = warped_bgr.shape[:2]

        # 2. Tầng 2 & 3: Quét FOD và Bóc tách quang học HSV
        neon_mask = core_engine.evaluator.extract_tray_color_mask(warped_bgr)
        tool_mask = core_engine.evaluator.extract_tool_material_mask(warped_bgr, neon_mask)
        tool_mask[:35, :] = 0; tool_mask[365:, :] = 0
        tool_mask[:, :25] = 0; tool_mask[:, -25:] = 0

        total_neon_px = int(np.count_nonzero(neon_mask))
        total_tool_px = int(np.count_nonzero(tool_mask))
        total_tray_area = float(max(1, h_w * w_w))
        neon_ratio_total = round(float(total_neon_px) / total_tray_area, 4)
        metal_ratio_total = round(float(total_tool_px) / total_tray_area, 4)

        slot_count = expected_slot_count or 6
        tray_meta = pipeline_service.db.get_tray(tray_id)
        if tray_meta and not expected_slot_count:
            slot_count = tray_meta.get("slot_count", slot_count)
            if not custom_slots and tray_meta.get("custom_slots_json"):
                try:
                    custom_slots = json.loads(tray_meta["custom_slots_json"])
                except Exception:
                    pass

        slot_regions = []
        w_step = float(w_w) / float(slot_count)
        h_step = float(h_w) / float(slot_count)
        resolved_ori = (orientation or "vertical").lower()
        for s_idx in range(slot_count):
            if custom_slots and s_idx < len(custom_slots):
                cs = custom_slots[s_idx]
                slot_regions.append((int(cs.get("x1", 0)), int(cs.get("y1", 0)), int(cs.get("x2", w_w)), int(cs.get("y2", h_w))))
            elif resolved_ori == "horizontal":
                slot_regions.append((0, int(s_idx * h_step), int(w_w), int((s_idx + 1) * h_step)))
            else:
                slot_regions.append((int(s_idx * w_step), 0, int((s_idx + 1) * w_step), int(h_w)))

        fod_items = core_engine.scan_surface_fod(warped_bgr, slot_regions)

        reference_comparison = None
        comparison_mask = None
        if reference_warped is not None:
            quality_gate = ImageQualityGate()
            current_quality = quality_gate.assess(warped_bgr)
            reference_quality = quality_gate.assess(reference_warped)
            global_foreground = BaselineObjectExtractor().extract(warped_bgr, reference_warped)
            reference_cavity_mask = AdaptiveSegmenter().extract_tray_cavity_mask(reference_warped)
            inner_rim_contours = derive_inner_rim_contours_from_colored_floor(reference_cavity_mask, slot_regions)
            try:
                registered_rims = json.loads(rim_contours_json) if rim_contours_json else []
            except json.JSONDecodeError as exc:
                raise HTTPException(status_code=400, detail="Dữ liệu viền hốc không hợp lệ.") from exc
            if not isinstance(registered_rims, list):
                raise HTTPException(status_code=400, detail="Dữ liệu viền hốc phải là một danh sách.")
            manual_rim_by_slot = {}
            for item in registered_rims:
                if not isinstance(item, dict) or not item.get("rim_contour"):
                    raise HTTPException(status_code=400, detail="Mỗi hốc phải có một viền cơ khí.")
                index = int(item.get("slot_index", 0))
                if index < 1 or index > slot_count or index in manual_rim_by_slot:
                    raise HTTPException(status_code=400, detail="Chỉ số viền hốc bị lặp hoặc nằm ngoài số hốc đã chọn.")
                manual_rim_by_slot[index] = item
            # A coloured floor contour is observational evidence only.  It is
            # never silently promoted to approved mechanical pocket geometry.
            rim_by_slot = dict(manual_rim_by_slot)
            missing_geometry = [str(index) for index in range(1, slot_count + 1) if index not in rim_by_slot]
            placement_inspector = SlotPlacementInspector()
            comparison_mask = global_foreground.mask.copy()
            comparison_slots = []
            for index in range(1, slot_count + 1):
                rim = rim_by_slot.get(index)
                if rim is None:
                    continue
                try:
                    geometry = slot_geometry_from_rim(
                        index,
                        tuple(tuple(point) for point in rim["rim_contour"]),
                        warped_bgr.shape[:2],
                    )
                except (TypeError, ValueError) as exc:
                    raise HTTPException(status_code=400, detail=f"Viền hốc {index} không hợp lệ: {exc}") from exc
                metrics = placement_inspector.inspect(warped_bgr, reference_warped, geometry)
                comparison_mask = cv2.bitwise_or(comparison_mask, metrics.foreground_mask)
                comparison_slots.append({
                    "slot_index": metrics.slot_index,
                    "state": metrics.state.value,
                    "foreground_area_px": metrics.foreground_area_px,
                    "presence_area_ratio": metrics.presence_area_ratio,
                    "containment_ratio": metrics.containment_ratio,
                    "spillover_ratio": metrics.spillover_ratio,
                    "angle_deviation_deg": metrics.angle_deviation_deg,
                    "length_px": metrics.length_px,
                    "width_px": metrics.width_px,
                    "object_contour": [list(point) for point in metrics.object_contour] if metrics.object_contour else None,
                    "reasons": list(metrics.reasons),
                })
            reference_comparison = {
                "usable": not missing_geometry and current_quality.usable and reference_quality.usable and global_foreground.usable,
                "missing_geometry_slots": missing_geometry,
                "inner_rims_detected": sum(contour is not None for contour in inner_rim_contours),
                "manual_rim_overrides": sorted(manual_rim_by_slot),
                "object_contours_detected": sum(1 for slot in comparison_slots if slot["object_contour"]),
                "global_object_extraction": {
                    "contours": [[list(point) for point in contour] for contour in global_foreground.contours],
                    "foreground_ratio": global_foreground.foreground_ratio,
                    "usable": global_foreground.usable,
                    "reasons": list(global_foreground.reasons),
                },
                "current_quality": {"usable": current_quality.usable, "reasons": list(current_quality.reasons)},
                "reference_quality": {"usable": reference_quality.usable, "reasons": list(reference_quality.reasons)},
                "slots": comparison_slots,
            }

        # Vẽ overlay ảnh FOD và ảnh nắn phẳng
        annotated_rect = warped_bgr.copy()
        for fod in fod_items:
            bx, by, bw, bh = fod["bbox"]
            cv2.rectangle(annotated_rect, (bx, by), (bx + bw, by + bh), (0, 0, 255), 2)
            cv2.putText(annotated_rect, f"FOD {fod['area_px']}px", (bx, max(15, by - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 1, cv2.LINE_AA)

        annotated_raw = img_bgr.copy()
        pts = np.array(resolved_corners, np.int32).reshape((-1, 1, 2))
        cv2.polylines(annotated_raw, [pts], isClosed=True, color=(0, 255, 255), thickness=3)
        for idx, pt in enumerate(resolved_corners):
            cv2.circle(annotated_raw, (int(pt[0]), int(pt[1])), 8, (0, 0, 255), -1)
            cv2.putText(annotated_raw, f"P{idx+1}", (int(pt[0]) + 10, int(pt[1]) + 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

        # 3. Chạy qua Bộ Lõi
        req = InspectionRequest(
            raw_image_bgr=img_bgr,
            tray_id=tray_id,
            operator=OperatorContext(user_id=user_id, user_name=user_name, action_intent="DEEP_TELEMETRY"),
            custom_corners=resolved_corners,
            custom_slots=custom_slots,
            orientation=orientation,
            expected_slot_count=slot_count
        )
        audit_res = core_engine.process(req)
        # Deep telemetry is an observation endpoint. It must never actuate
        # hardware while registration and foreground confidence are under review.

        # 3.1. Tạo lớp ảnh trực quan so khớp lồng 2 viền (Viền Hốc Chuẩn Baseline vs Viền Vật Thực Tế)
        contour_overlay_bgr = warped_bgr.copy()
        if reference_comparison is not None:
            for contour in reference_comparison["global_object_extraction"]["contours"]:
                cv2.polylines(contour_overlay_bgr, [np.asarray(contour, dtype=np.int32)], True, (0, 0, 255), 2)
            for index, floor in enumerate(inner_rim_contours, start=1):
                if floor:
                    cv2.polylines(contour_overlay_bgr, [np.asarray(floor, dtype=np.int32)], True, (0, 191, 255), 1)
                    cv2.putText(contour_overlay_bgr, f"floor {index}", floor[0], cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 191, 255), 1)
            for index, rim in rim_by_slot.items():
                geometry = slot_geometry_from_rim(index, tuple(tuple(point) for point in rim["rim_contour"]), warped_bgr.shape[:2])
                cv2.polylines(contour_overlay_bgr, [np.asarray(geometry.slot_polygon, dtype=np.int32)], True, (0, 255, 0), 2)
                cv2.polylines(contour_overlay_bgr, [np.asarray(geometry.allowed_polygon, dtype=np.int32)], True, (255, 255, 0), 1)
            for slot in comparison_slots:
                if slot["object_contour"]:
                    cv2.polylines(contour_overlay_bgr, [np.asarray(slot["object_contour"], dtype=np.int32)], True, (0, 0, 255), 2)
        else:
            contour_overlay_bgr = core_engine.render_contour_fitting_overlay(warped_bgr, audit_res.slots_detail)

        h_matrix_list = [[round(float(val), 6) for val in row] for row in homography_matrix]

        return {
            "success": True,
            "tray_id": tray_id,
            "sample_filename": sample_fn,
            "execution_time_ms": audit_res.execution_time_ms,
            "verdict": "REVIEW_REQUIRED",
            "violation_severity": "REVIEW_REQUIRED",
            "nominal_capacity": audit_res.nominal_capacity,
            "detected_occupied": audit_res.detected_occupied,
            "detected_vacant": audit_res.detected_vacant,
            "invalid_count": audit_res.invalid_count,
            "status_message": "Quan sát thử nghiệm: contour foreground chưa là phán quyết lõi hay lệnh vận hành.",
            "layer_1_homography": {
                "source_corners": resolved_corners,
                "target_dimensions": [w_w, h_w],
                "homography_matrix_3x3": h_matrix_list
            },
            "layer_2_surface_fod": {
                "detected_count": len(fod_items),
                "items": fod_items
            },
            "layer_3_photometry": {
                "neon_exposed_ratio_total": neon_ratio_total,
                "metal_density_ratio_total": metal_ratio_total
            },
            "layer_4_slots": [
                {
                    "slot_index": s.slot_index,
                    "expected_sku": s.expected_sku,
                    "state": s.state.value,
                    "verdict": s.slot_verdict.value,
                    "error_message": s.error_message,
                    "color_metrics": {
                        "exposed_ratio": s.color_metrics.exposed_ratio,
                        "is_empty": s.color_metrics.is_empty,
                        "tail_exposed_ratio": s.color_metrics.tail_exposed_ratio,
                    },
                    "contour_metrics": {
                        "containment_ratio": s.containment_ratio,
                        "spillover_ratio": s.spillover_ratio,
                        "max_spillover_px": s.max_spillover_px,
                        "tilt_angle_deg": s.tilt_angle_deg,
                        "in_band_ratio": s.in_band_ratio,
                        "band_match_score": s.band_match_score,
                        "feedback_tier": s.feedback_tier,
                        "is_misaligned": (s.state.value in ["TILTED", "TILTED_MISALIGNED"]) or s.color_metrics.is_tilted or (s.spillover_ratio > 0.15 and s.max_spillover_px > 15.0),
                        "pocket_pts_count": len(s.pocket_contour) if s.pocket_contour else 0,
                        "tool_pts_count": len(s.tool_contour) if s.tool_contour else 0
                    },
                    "identity_metrics": {
                        "matched_sku": s.identity_metrics.matched_sku if s.identity_metrics else None,
                        "similarity_score": s.identity_metrics.similarity_score if s.identity_metrics else 0.0,
                        "geometric_similarity": s.identity_metrics.geometric_similarity if s.identity_metrics else 0.0,
                        "ai_similarity": s.identity_metrics.ai_similarity if s.identity_metrics else 0.0,
                    } if s.identity_metrics else None,
                    "crop_image_url": f"/data/evidence/crop_slot_{s.slot_index}_{tray_id}.png"
                }
                for s in audit_res.slots_detail
            ],
            "layer_4_reference_comparison": reference_comparison,
            "layer_5_modbus_and_forensics": {
                "coil_00003_door_allowed": False,
                "coil_00004_carousel_allowed": False,
                "register_30002_error_code": "OBSERVATION_ONLY",
                "forensic_logs": [
                    {
                        "ticket_id": f.ticket_id,
                        "violation_code": f.violation_code,
                        "violation_name": f.violation_name,
                        "severity": f.severity.value,
                        "description": f.description,
                        "slot_index": f.slot_index,
                        "tail_exposed_ratio": f.tail_exposed_ratio,
                        "tilt_angle_deg": f.tilt_angle_deg,
                        "timestamp": f.timestamp
                    }
                    for f in audit_res.forensic_logs
                ]
            },
            "images": {
                "raw_annotated": pipeline_service.encode_image_base64(annotated_raw),
                "rectified_topdown": pipeline_service.encode_image_base64(annotated_rect),
                "neon_mask": pipeline_service.encode_image_base64(neon_mask, format_ext=".png"),
                "tool_mask": pipeline_service.encode_image_base64(tool_mask, format_ext=".png"),
                "contour_overlay": pipeline_service.encode_image_base64(contour_overlay_bgr, format_ext=".png")
                ,"reference_rectified": pipeline_service.encode_image_base64(reference_warped) if reference_warped is not None else None
                ,"reference_difference_mask": pipeline_service.encode_image_base64(comparison_mask, format_ext=".png") if comparison_mask is not None else None
            }
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/audit/batch-benchmark")
def audit_batch_benchmark():
    """Thực hiện kiểm thử hàng loạt toàn bộ 11 kịch bản ảnh thực tế từ nhà máy."""
    try:
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        scenarios = [
            {
                "id": "SCN_01",
                "file": "data/photorealistic_test_suite/01_all_occupied.jpg",
                "title": "Khay Đầy Đủ 6 Cờ Lê Chuẩn",
                "expected_verdict": "PASS",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 0,
                "category": "Hoàn hảo"
            },
            {
                "id": "SCN_02",
                "file": "data/photorealistic_test_suite/02_one_borrowed.jpg",
                "title": "Khay Đã Mượn 1 Cờ Lê (Hốc #2 Rỗng)",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 2,
                "category": "Quản lý kho"
            },
            {
                "id": "SCN_03",
                "file": "data/photorealistic_test_suite/03_size_mismatch_12_in_14.jpg",
                "title": "Cắm Nhầm Cỡ Cờ Lê (12mm vào hốc 14mm)",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 103,
                "category": "Sai quy cách"
            },
            {
                "id": "SCN_04",
                "file": "data/photorealistic_test_suite/04_skewed_misaligned.jpg",
                "title": "Dụng Cụ Kênh Xốp (> 25°)",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": False,
                "expected_error": 104,
                "category": "Nguy cơ cơ học"
            },
            {
                "id": "SCN_05",
                "file": "data/photorealistic_test_suite/05_foreign_object_debris.jpg",
                "title": "Dị Vật FOD Bu Lông Bề Mặt Khay",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 4,
                "category": "Dị vật lạ"
            },
            {
                "id": "SCN_06",
                "file": "data/photorealistic_test_suite/06_all_empty.jpg",
                "title": "Khay Sai Quy Cách / Kênh Xốp (Mẫu 06)",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 103,
                "category": "Sai quy cách"
            },
            {
                "id": "SCN_07",
                "file": "data/photorealistic_test_suite/07_tray7_screwdrivers_occupied.jpg",
                "title": "Từ Chối Khác Loại: Khay Tô Vít Vào Khay Cờ Lê",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 101,
                "category": "Vật lạ / Khác loại"
            },
            {
                "id": "SCN_08",
                "file": "data/photorealistic_test_suite/08_tray7_screwdriver_empty_pocket.jpg",
                "title": "Từ Chối Khác Loại: Tô Vít Khuyết Hốc",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 101,
                "category": "Vật lạ / Khác loại"
            },
            {
                "id": "SCN_09",
                "file": "data/photorealistic_test_suite/09_tray7_wrench_empty_pocket.jpg",
                "title": "Từ Chối Khác Loại: Cờ Lê Khay Khác",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 101,
                "category": "Vật lạ / Khác loại"
            },
            {
                "id": "SCN_10",
                "file": "data/photorealistic_test_suite/10_tray7_single_screwdriver_slot.jpg",
                "title": "Từ Chối Khác Loại: Tô Vít Đơn Chiếc",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 101,
                "category": "Vật lạ / Khác loại"
            },
            {
                "id": "SCN_11",
                "file": "data/photorealistic_test_suite/11_tray7_screwdrivers_cyan_relief.jpg",
                "title": "Từ Chối Khác Loại: Khay Đáy Cyan Khác Loại",
                "expected_verdict": "FAIL",
                "expected_door": True,
                "expected_rotation": True,
                "expected_error": 101,
                "category": "Quang phổ lạ"
            }
        ]

        results = []
        latencies = []
        matched_verdicts = 0
        door_integrity_count = 0
        rotation_correct_count = 0
        tp = 0; fp = 0; tn = 0; fn = 0

        for scn in scenarios:
            full_p = os.path.normpath(os.path.join(base_dir, scn["file"]))
            if not os.path.exists(full_p):
                continue

            img_bgr = cv2.imread(full_p)
            if img_bgr is None:
                continue

            req = InspectionRequest(
                raw_image_bgr=img_bgr,
                tray_id="khay_co_le_8_19mm",
                operator=OperatorContext(user_id="BENCHMARK", user_name="Automated Test", action_intent="AUDIT")
            )
            audit_res = core_engine.process(req)
            latencies.append(audit_res.execution_time_ms)

            actual_verdict = audit_res.verdict.value
            is_verdict_match = (actual_verdict == scn["expected_verdict"])
            if is_verdict_match:
                matched_verdicts += 1

            if audit_res.modbus_close_door_allowed is True:
                door_integrity_count += 1

            if audit_res.carousel_rotation_allowed == scn["expected_rotation"]:
                rotation_correct_count += 1

            expected_anomaly = (scn["expected_verdict"] == "FAIL")
            actual_anomaly = (actual_verdict == "FAIL")
            if expected_anomaly and actual_anomaly:
                tp += 1
            elif not expected_anomaly and not actual_anomaly:
                tn += 1
            elif not expected_anomaly and actual_anomaly:
                fp += 1
            elif expected_anomaly and not actual_anomaly:
                fn += 1

            results.append({
                "scenario_id": scn["id"],
                "title": scn["title"],
                "category": scn["category"],
                "file_path": scn["file"],
                "expected_verdict": scn["expected_verdict"],
                "actual_verdict": actual_verdict,
                "verdict_match": is_verdict_match,
                "door_allowed": audit_res.modbus_close_door_allowed,
                "rotation_allowed": audit_res.carousel_rotation_allowed,
                "expected_rotation": scn["expected_rotation"],
                "modbus_error_code": audit_res.modbus_error_code,
                "detected_occupied": audit_res.detected_occupied,
                "detected_vacant": audit_res.detected_vacant,
                "invalid_count": audit_res.invalid_count,
                "execution_time_ms": audit_res.execution_time_ms,
                "forensic_tickets": len(audit_res.forensic_logs)
            })

        total = len(results)
        acc = round((matched_verdicts / total * 100), 1) if total > 0 else 0.0
        door_pct = round((door_integrity_count / total * 100), 1) if total > 0 else 0.0
        rot_pct = round((rotation_correct_count / total * 100), 1) if total > 0 else 0.0

        precision = round(tp / (tp + fp) * 100, 1) if (tp + fp) > 0 else 100.0
        recall = round(tp / (tp + fn) * 100, 1) if (tp + fn) > 0 else 100.0
        f1 = round(2 * precision * recall / (precision + recall), 1) if (precision + recall) > 0 else 100.0

        lat_sorted = sorted(latencies) if latencies else [0]
        p50 = lat_sorted[int(len(lat_sorted) * 0.50)]
        p95 = lat_sorted[min(len(lat_sorted) - 1, int(len(lat_sorted) * 0.95))]

        return {
            "success": True,
            "total_scenarios": total,
            "metrics": {
                "accuracy_pct": acc,
                "precision_pct": precision,
                "recall_pct": recall,
                "f1_score": f1,
                "door_safety_integrity_pct": door_pct,
                "rotation_interlock_accuracy_pct": rot_pct,
                "latency_min_ms": round(min(latencies), 1) if latencies else 0,
                "latency_avg_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0,
                "latency_p50_ms": round(p50, 1),
                "latency_p95_ms": round(p95, 1),
                "latency_max_ms": round(max(latencies), 1) if latencies else 0
            },
            "confusion_matrix": {
                "true_positive": tp,
                "true_negative": tn,
                "false_positive": fp,
                "false_negative": fn
            },
            "scenarios": results
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/operation/inspect-single")

async def inspect_single(
    request: Request,
    image: Optional[UploadFile] = File(None),
    sample_path: Optional[str] = Form(None),
    tray_id: str = Form("khay_co_le_8_19mm"),
    corners_json: Optional[str] = Form(None),
    slot_count: int = Form(6),
    stage_name: str = Form("Kiểm Tra Độc Lập"),
    orientation: Optional[str] = Form(None),
    custom_slots_json: Optional[str] = Form(None),
    profile_run_id: Optional[str] = Form(None),
    request_id: Optional[str] = Form(None),
    profile_revision: Optional[str] = Form(None),
    legacy_test_mode: bool = Form(False),
):
    """Thực thi toàn bộ quy trình thị giác máy từng bước trên một ảnh duy nhất."""
    if not legacy_test_mode:
        if not profile_run_id:
            runs = accepted_runs_for_tray(RUNS_DIR, tray_id)
            if len(runs) != 1:
                raise HTTPException(status_code=409, detail="Cần profile_run_id của setup ảnh mới; không dùng lõi legacy tự động.")
            profile_run_id = runs[0]
        return await inspect_against_saved_setup(request, profile_run_id, tray_id, image,
            corners_json, request_id, profile_revision, "background", "browser-upload", None, None)
    try:
        corners = None
        if corners_json:
            try:
                corners = json.loads(corners_json)
            except Exception:
                corners = None
        img_bgr = None
        if image:
            content = await image.read()
            nparr = np.frombuffer(content, np.uint8)
            img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        elif sample_path:
            full_p = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path))
            if os.path.exists(full_p):
                img_bgr = cv2.imread(full_p)

        if img_bgr is None:
            raise HTTPException(status_code=400, detail="Không thể nạp ảnh kiểm tra!")

        tray_meta = pipeline_service.db.get_tray(tray_id)
        if tray_meta:
            slot_count = tray_meta.get("slot_count", slot_count)
            if not orientation:
                orientation = tray_meta.get("orientation", "vertical")

        custom_slots = None
        if custom_slots_json:
            try:
                custom_slots = json.loads(custom_slots_json)
            except Exception:
                custom_slots = None

        res = pipeline_service.inspect_stage_step_by_step(
            img_bgr=img_bgr,
            tray_id=tray_id,
            corners=corners,
            slot_count=slot_count,
            stage_name=stage_name,
            orientation=orientation or "vertical",
            custom_slots=custom_slots
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/operation/execute-transaction")
async def execute_transaction(
    user_id: str = Form(...),
    user_name: str = Form(...),
    action: str = Form(...),  # BORROW hoặc RETURN
    frame_id: Optional[str] = Form(None),
    tray_id: str = Form(...),
    target_tool_uid: str = Form(...),
    target_slot_index: int = Form(...),
    corners_json: Optional[str] = Form(None),
    slot_count: int = Form(6),
    # Ảnh lần 1 (Before)
    image_1: Optional[UploadFile] = File(None),
    sample_path_1: Optional[str] = Form(None),
    # Ảnh lần 2 (After)
    image_2: Optional[UploadFile] = File(None),
    sample_path_2: Optional[str] = Form(None),
    profile_run_id: Optional[str] = Form(None),
    target_pocket_id: Optional[str] = Form(None),
    request_id: Optional[str] = Form(None),
    profile_revision: Optional[str] = Form(None),
    legacy_test_mode: bool = Form(False),
):
    """
    Bước 2: Vận hành kiểm định kép (Lần 1 vs Lần 2) và tự động ghi sổ cái truy vết trách nhiệm.
    """
    if not legacy_test_mode:
        if not profile_run_id or not target_pocket_id or image_1 is None or image_2 is None:
            raise HTTPException(status_code=409, detail="Dùng profile_run_id, target_pocket_id và hai ảnh upload cho lõi mới. Slot index legacy không tự ánh xạ sang hốc.")
        return await profile_transaction(profile_run_id, tray_id, action, target_pocket_id,
            image_1, image_2, None, None, request_id, profile_revision, user_id, "browser-upload", frame_id)
    try:
        corners = None
        if corners_json:
            try:
                corners = json.loads(corners_json)
            except Exception:
                corners = None
        
        # Đọc ảnh 1
        img1 = None
        if image_1:
            c1 = await image_1.read()
            img1 = cv2.imdecode(np.frombuffer(c1, np.uint8), cv2.IMREAD_COLOR)
        elif sample_path_1:
            p1 = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path_1))
            if os.path.exists(p1):
                img1 = cv2.imread(p1)

        # Đọc ảnh 2
        img2 = None
        if image_2:
            c2 = await image_2.read()
            img2 = cv2.imdecode(np.frombuffer(c2, np.uint8), cv2.IMREAD_COLOR)
        elif sample_path_2:
            p2 = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", sample_path_2))
            if os.path.exists(p2):
                img2 = cv2.imread(p2)

        if img1 is None or img2 is None:
            raise HTTPException(status_code=400, detail="Cần cung cấp đầy đủ cả Ảnh Lần 1 và Ảnh Lần 2 để đối chiếu!")

        # Luôn xác định thông số khay & khung chính xác từ CSDL
        tray_meta = pipeline_service.db.get_tray(tray_id)
        if tray_meta:
            slot_count = tray_meta.get("slot_count", slot_count)
            if not frame_id:
                frame_id = tray_meta.get("frame_id", "FR_01")

        # Tự động nhận diện góc hiệu chuẩn từng ảnh mẫu nếu người dùng chọn từ tập ảnh thực tế
        c1 = pipeline_service.resolve_corners(
            sample_path=sample_path_1,
            tray_id=tray_id,
            custom_corners=corners
        )
        c2 = pipeline_service.resolve_corners(
            sample_path=sample_path_2,
            tray_id=tray_id,
            custom_corners=corners
        )

        result = pipeline_service.execute_borrow_return_operation(
            user_id=user_id,
            user_name=user_name,
            action=action,
            frame_id=frame_id,
            tray_id=tray_id,
            target_tool_uid=target_tool_uid,
            target_slot_index=target_slot_index,
            corners=corners,
            corners_1=c1,
            corners_2=c2,
            img_check_1_bgr=img1,
            img_check_2_bgr=img2,
            slot_count=slot_count
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/custody/logs")
def get_custody_logs(limit: int = 50):
    """Lấy danh sách lịch sử truy vết sổ cái mượn/trả từ SQLite."""
    return pipeline_service.db.get_custody_logs(limit=limit)


@app.get("/api/users")
def get_users():
    return SYSTEM_USERS


@app.post("/api/users")
def add_user(user_id: str = Form(...), user_name: str = Form(...), role: str = Form("Kỹ sư cơ khí"), department: str = Form("Phân xưởng CNC")):
    new_u = {"user_id": user_id, "user_name": user_name, "role": role, "department": department}
    SYSTEM_USERS.append(new_u)
    return new_u


@app.get("/api/modbus/telemetry")
def get_modbus_telemetry():
    return pipeline_service.modbus.get_telemetry_state()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.system.app.main:app", host="127.0.0.1", port=8000, reload=True)
