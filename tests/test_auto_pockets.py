"""Tests for Auto-Pocket Discovery and Arbitrary Custom ROI Slicing."""

import os
import json
import pytest
import numpy as np
import cv2
from starlette.testclient import TestClient

from src.system.app.main import app, pipeline_service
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


def test_auto_detect_pockets_method():
    """Kiểm tra thuật toán phát hiện hốc tự động trên ảnh bọt xốp 5S 2D."""
    # Tạo ảnh giả lập khay 800x400 với 3 hốc màu Cyan (HSV 100, 200, 200) trên nền đen
    warped = np.zeros((400, 800, 3), dtype=np.uint8)
    warped[:] = (30, 30, 30) # nền tối

    # Hốc 1: [50, 50, 200, 350] - màu cyan
    warped[50:350, 50:200] = (255, 200, 0) # BGR của cyan/blue neon
    # Hốc 2: [250, 80, 500, 320]
    warped[80:320, 250:500] = (255, 200, 0)
    # Hốc 3: [550, 60, 750, 340]
    warped[60:340, 550:750] = (255, 200, 0)

    pockets = pipeline_service.auto_detect_pockets(warped, min_area=800)
    assert len(pockets) == 3, f"Phải phát hiện đúng 3 hốc, thực tế: {len(pockets)}"

    for i, p in enumerate(pockets):
        assert "x1" in p and "y1" in p and "x2" in p and "y2" in p
        assert p["x2"] > p["x1"]
        assert p["y2"] > p["y1"]
        assert p["slot_index"] == i


def test_api_auto_detect_pockets(client):
    """Kiểm tra endpoint /api/setup/auto-detect-pockets."""
    img = np.zeros((600, 1000, 3), dtype=np.uint8)
    img[:] = (20, 20, 20)
    # Vùng khay
    img[100:500, 100:900] = (40, 40, 40)
    # Hốc neon
    img[150:450, 200:400] = (255, 200, 0)
    img[150:450, 500:700] = (255, 200, 0)

    _, buf = cv2.imencode(".jpg", img)
    corners = [[100, 100], [900, 100], [900, 500], [100, 500]]

    response = client.post(
        "/api/setup/auto-detect-pockets",
        files={"image": ("test.jpg", buf.tobytes(), "image/jpeg")},
        data={"corners_json": json.dumps(corners), "min_area": "500"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["detected_count"] == 2
    assert len(data["pockets"]) == 2
    assert "rectified_image" in data


def test_save_and_inspect_custom_slots(client):
    """Kiểm tra lưu khay với hốc tự do và kiểm định chính xác theo bounding box riêng."""
    custom_slots = [
        {"slot_index": 0, "x1": 50, "y1": 50, "x2": 250, "y2": 350, "width": 200, "height": 300},
        {"slot_index": 1, "x1": 350, "y1": 80, "x2": 750, "y2": 320, "width": 400, "height": 240}
    ]

    corners = [[50, 50], [750, 50], [750, 350], [50, 350]]

    # 1. Lưu cấu hình khay với custom_slots_json
    save_res = client.post(
        "/api/setup/save-tray",
        data={
            "frame_id": "FR_CUSTOM",
            "frame_name": "Khung Tự Do",
            "tray_id": "khay_custom_test",
            "tray_name": "Khay Hốc Tự Do",
            "slot_count": 2,
            "orientation": "custom",
            "corners_json": json.dumps(corners),
            "custom_slots_json": json.dumps(custom_slots)
        }
    )
    assert save_res.status_code == 200

    # 2. Kiểm tra CSDL đã lưu custom_slots_json
    tray_db = pipeline_service.db.get_tray("khay_custom_test")
    assert tray_db is not None
    assert "custom_slots_json" in tray_db
    saved_slots = json.loads(tray_db["custom_slots_json"])
    assert len(saved_slots) == 2
    assert saved_slots[0]["x1"] == 50

    # 3. Tạo ảnh và chạy kiểm tra inspect-single với custom slots
    img = np.zeros((400, 800, 3), dtype=np.uint8)
    img[:] = (30, 30, 30)
    # Hốc 1 trống (màu neon)
    img[50:350, 50:250] = (255, 200, 0)
    # Hốc 2 trống (màu neon)
    img[80:320, 350:750] = (255, 200, 0)

    _, buf = cv2.imencode(".jpg", img)

    inspect_res = client.post(
        "/api/operation/inspect-single",
        files={"image": ("test_custom.jpg", buf.tobytes(), "image/jpeg")},
        data={
            "tray_id": "khay_custom_test",
            "corners_json": json.dumps(corners),
            "slot_count": 2,
            "legacy_test_mode": "true",
            "custom_slots_json": json.dumps(custom_slots)
        }
    )
    assert inspect_res.status_code == 200
    inspect_data = inspect_res.json()
    assert len(inspect_data["slots"]) == 2
    # Cả 2 hốc đều là VACANT (vì đầy màu neon phản quang)
    for slot in inspect_data["slots"]:
        assert slot["state"] == "VACANT"
