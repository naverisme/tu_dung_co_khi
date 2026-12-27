"""Unit & Integration Tests for Tray Slot Orientation (Vertical Default vs Horizontal).

Verifies:
1. AdaptiveSegmenter analyze_slot works for both vertical and horizontal orientations.
2. CustodyManager trays schema supports and persists orientation (defaulting to 'vertical').
3. /api/setup/save-tray properly accepts and stores orientation='horizontal' and orientation='vertical'.
4. /api/setup/register-slot-master respects orientation when slicing slot crops.
5. /api/operation/inspect-single correctly inspects trays with horizontal slots.
"""

import os
import json
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.system.app.main import app, pipeline_service
from src.ai_vision.inspection.adaptive_segmenter import AdaptiveSegmenter
from src.system.app import main as application
from src.system.app.pipeline_service import PipelineService
import sys


@pytest.fixture(autouse=True)
def isolated_legacy_service(tmp_path, monkeypatch):
    service = PipelineService(db_path=str(tmp_path / "custody.sqlite3"))
    service.evidence_dir = str(tmp_path / "evidence")
    os.makedirs(service.evidence_dir, exist_ok=True)
    monkeypatch.setattr(application, "pipeline_service", service)
    monkeypatch.setattr(sys.modules[__name__], "pipeline_service", service)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def synthetic_tray_images():
    """Tạo ảnh khay giả lập 800x400 với xốp màu Cyan và dao cụ kim loại mờ."""
    # Khay 800x400
    tray_img = np.zeros((400, 800, 3), dtype=np.uint8)
    tray_img[:] = (20, 20, 20)
    
    # 3 hốc ngang (mỗi hốc cao ~133px, rộng 800px)
    # Hốc 1: Dao kim loại ngang che phủ hốc rãnh
    tray_img[50:110, 80:620] = [180, 180, 180]
    
    # Hốc 2: RÃNH TRỐNG LỘ ĐÁY CYAN (không có dao cụ)
    # Lớp xốp đáy Cyan trong hốc rãnh khoét (BGR ~ [200, 180, 20])
    tray_img[150:240, 60:740] = [200, 180, 20]
    
    # Hốc 3: Dao kim loại ngang che phủ hốc rãnh
    tray_img[280:340, 100:600] = [210, 210, 210]
    
    return tray_img


def test_adaptive_segmenter_horizontal_vs_vertical(synthetic_tray_images):
    """Kiểm tra AdaptiveSegmenter phân tích chính xác cả hốc ngang lẫn hốc dọc."""
    segmenter = AdaptiveSegmenter(target_dimensions=(800, 400), border_margins=(10, 10, 10, 10))
    cavity_mask = segmenter.extract_tray_cavity_mask(synthetic_tray_images)
    tool_mask = segmenter.extract_tool_foreground_mask(synthetic_tray_images, cavity_mask)

    # 1. Kiểm tra Hốc 1 (Ngang: y từ 0..133) -> Phải phát hiện CÓ DAO CỤ
    res_slot1 = segmenter.analyze_slot(
        rectified_bgr=synthetic_tray_images,
        x_start=0,
        x_end=800,
        y_start=0,
        y_end=133,
        cavity_mask=cavity_mask,
        tool_mask=tool_mask,
        orientation="horizontal"
    )
    assert res_slot1["is_empty"] is False
    assert res_slot1["has_significant_tool"] is True

    # 2. Kiểm tra Hốc 2 (Ngang: y từ 134..266) -> Phải phát hiện TRỐNG (VACANT)
    res_slot2 = segmenter.analyze_slot(
        rectified_bgr=synthetic_tray_images,
        x_start=0,
        x_end=800,
        y_start=134,
        y_end=266,
        cavity_mask=cavity_mask,
        tool_mask=tool_mask,
        orientation="horizontal"
    )
    assert res_slot2["is_empty"] is True

    # 3. Kiểm tra Hốc Dọc mặc định (Vertical) vẫn hoạt động hoàn hảo
    res_vert = segmenter.analyze_slot(
        rectified_bgr=synthetic_tray_images,
        x_start=0,
        x_end=266,
        cavity_mask=cavity_mask,
        tool_mask=tool_mask,
        orientation="vertical"
    )
    assert "is_empty" in res_vert
    assert "tool_ratio" in res_vert


def test_database_and_save_tray_orientation(client):
    """Kiểm tra lưu khay với hướng ngang và truy xuất CSDL."""
    # 1. Lưu khay hốc ngang
    res = client.post("/api/setup/save-tray", data={
        "frame_id": "FR_HORIZ",
        "frame_name": "Khung Thử Nghiệm Hốc Ngang",
        "shelf_level": 2,
        "tray_id": "khay_thu_nghiem_ngang",
        "tray_name": "Khay Hốc Ngang 3 Vị Trí",
        "slot_count": 3,
        "orientation": "horizontal",
        "corners_json": json.dumps([[50, 50], [750, 50], [750, 350], [50, 350]])
    })
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["orientation"] == "horizontal"

    # 2. Tra cứu từ CSDL SQLite
    tray_db = pipeline_service.db.get_tray("khay_thu_nghiem_ngang")
    assert tray_db is not None
    assert tray_db["orientation"] == "horizontal"
    assert tray_db["slot_count"] == 3

    # 3. Lưu khay hốc dọc mặc định
    res_vert = client.post("/api/setup/save-tray", data={
        "frame_id": "FR_VERT",
        "frame_name": "Khung Thử Nghiệm Hốc Dọc",
        "shelf_level": 3,
        "tray_id": "khay_thu_nghiem_doc",
        "tray_name": "Khay Hốc Dọc Mặc Định",
        "slot_count": 5,
        "orientation": "vertical",
        "corners_json": json.dumps([[100, 100], [700, 100], [700, 300], [100, 300]])
    })
    assert res_vert.status_code == 200
    data_v = res_vert.json()
    assert data_v["orientation"] == "vertical"

    tray_db_v = pipeline_service.db.get_tray("khay_thu_nghiem_doc")
    assert tray_db_v["orientation"] == "vertical"


def test_horizontal_slot_master_registration_and_inspection(client, synthetic_tray_images):
    """Kiểm tra quy trình đăng ký mẫu chuẩn hốc ngang và kiểm định toàn khay."""
    created = client.post("/api/setup/save-tray", data={
        "frame_id": "FR_HORIZ", "frame_name": "Test frame", "shelf_level": 2,
        "tray_id": "khay_thu_nghiem_ngang", "tray_name": "Test tray", "slot_count": 3,
        "orientation": "horizontal", "corners_json": json.dumps([[0, 0], [800, 0], [800, 400], [0, 400]]),
    })
    assert created.status_code == 200
    # Mã hóa ảnh giả lập sang JPEG
    _, buf = cv2.imencode(".jpg", synthetic_tray_images)
    img_bytes = buf.tobytes()

    # 1. Đăng ký Mẫu Chuẩn vào Hốc Ngang #1 (slot_index = 0)
    files = {"image": ("test_horizontal_tray.jpg", img_bytes, "image/jpeg")}
    data = {
        "tray_id": "khay_thu_nghiem_ngang",
        "slot_index": 0,
        "tool_uid": "TOOL_HORIZ_01",
        "model_name": "Thước Cặp Cơ Khí Ngang 150mm",
        "nominal_size_mm": 150.0,
        "orientation": "horizontal",
        "corners_json": json.dumps([[0, 0], [800, 0], [800, 400], [0, 400]])
    }
    res_reg = client.post("/api/setup/register-slot-master", data=data, files=files)
    assert res_reg.status_code == 200
    reg_json = res_reg.json()
    assert reg_json["success"] is True
    assert reg_json["tool_uid"] == "TOOL_HORIZ_01"
    assert reg_json["embedding_dimension"] == 576

    # 2. Chạy kiểm định thị giác trên khay hốc ngang
    files_eval = {"image": ("test_horizontal_tray.jpg", img_bytes, "image/jpeg")}
    data_eval = {
        "tray_id": "khay_thu_nghiem_ngang",
        "corners_json": json.dumps([[0, 0], [800, 0], [800, 400], [0, 400]]),
        "slot_count": 3,
        "orientation": "horizontal",
        "stage_name": "Kiểm Tra Hốc Ngang",
        "legacy_test_mode": "true",
    }
    res_eval = client.post("/api/operation/inspect-single", data=data_eval, files=files_eval)
    assert res_eval.status_code == 200
    eval_json = res_eval.json()
    assert len(eval_json["slots"]) == 3
    
    # Hốc #1 (có dao cụ) và Hốc #2 (trống)
    slot1 = eval_json["slots"][0]
    slot2 = eval_json["slots"][1]
    
    assert slot1["slot_index"] == 1
    assert slot2["slot_index"] == 2
    assert slot2["state"] == "VACANT"
