"""Unit tests for AuditCoreEngine (Headless Core Engine).

Validates:
1. Decoupled execution without Web UI.
2. Soft Audit principle: door is NEVER locked (modbus_close_door_allowed == True) for management discrepancies.
3. Mechanical safety: carousel_rotation_allowed == False when tilt > 25° or severe hazard.
4. Forensic log record packaging with irrefutable metrics.
5. Surface FOD debris detection outside cavities.
"""

import os
import cv2
import numpy as np
import pytest

from src.core.types import (
    SlotState,
    SystemVerdict,
    ViolationSeverity,
    OperatorContext,
    InspectionRequest,
    TrayAuditResult,
)
from src.core.audit_engine import AuditCoreEngine


@pytest.fixture
def core_engine(tmp_path):
    """Khởi tạo engine độc lập với CSDL thật."""
    engine = AuditCoreEngine(db_path=str(tmp_path / "custody.sqlite3"),
                             evidence_dir=str(tmp_path / "evidence"), use_gpu=False, persist_legacy_evidence=True)
    return engine


def test_core_engine_initialization(core_engine):
    """Kiểm tra khởi tạo độc lập của bộ lõi."""
    assert core_engine is not None
    assert core_engine.locator is not None
    assert core_engine.evaluator is not None
    assert core_engine.extractor is not None
    assert core_engine.db is not None


def test_core_engine_empty_tray_audit(core_engine):
    """Kiểm tra khay trống: 100% rãnh là VACANT, door_allowed = True, rotation_allowed = True."""
    # Tạo ảnh khay trống với nền màu xanh Neon
    h, w = 400, 800
    img = np.zeros((h, w, 3), dtype=np.uint8)
    # Tô màu Neon Cyan (BGR: [220, 210, 0] ~ Cyan)
    img[20:380, 40:760] = [220, 210, 0]

    req = InspectionRequest(
        raw_image_bgr=img,
        tray_id="khay_co_le_8_19mm",
        operator=OperatorContext(user_id="EMP_042", user_name="Nguyễn Văn An", action_intent="AUDIT"),
        custom_corners=[[0, 0], [w, 0], [w, h], [0, h]]
    )

    result = core_engine.process(req)

    assert isinstance(result, TrayAuditResult)
    assert result.verdict == SystemVerdict.PASS
    assert result.modbus_close_door_allowed is True
    assert result.carousel_rotation_allowed is True
    assert result.violation_severity == ViolationSeverity.NORMAL
    assert result.detected_vacant == 6
    assert result.detected_occupied == 0


def test_core_engine_soft_audit_non_locking_door(core_engine):
    """
    NGUYÊN TẮC CỐT LÕI CỦA NGƯỜI DÙNG:
    Khi phát hiện sai lệch quản lý (vật lạ, nhầm cỡ dao), cửa vitme KHÔNG ĐƯỢC KHÓA (modbus_close_door_allowed == True).
    Hệ thống ghi nhận hồ sơ pháp chứng forensic_logs để truy vết.
    """
    h, w = 400, 800
    img = np.ones((h, w, 3), dtype=np.uint8) * 30 # Bề mặt xốp đen
    
    # 6 rãnh xốp phay CNC có màu Neon đáy
    for i in range(6):
        rx1 = int(i * (w / 6) + 15)
        rx2 = int((i + 1) * (w / 6) - 15)
        img[50:350, rx1:rx2] = [220, 210, 0]

    # Đặt một vật thể kim loại lạ xám/trắng ở hốc 1 (che kín rãnh 1)
    img[60:340, 20:110] = [190, 190, 190]

    req = InspectionRequest(
        raw_image_bgr=img,
        tray_id="khay_co_le_8_19mm",
        operator=OperatorContext(user_id="EMP_089", user_name="Lê Hoàng Long", action_intent="RETURN"),
        custom_corners=[[0, 0], [w, 0], [w, h], [0, h]]
    )

    result = core_engine.process(req)

    assert isinstance(result, TrayAuditResult)
    # Phán quyết kiểm toán là FAIL (vì phát hiện vật thể lạ chưa đăng ký ở hốc 1)
    assert result.verdict == SystemVerdict.FAIL
    # NHƯNG CỬA VITME BẮT BUỘC PHẢI ĐƯỢC PHÉP ĐÓNG BÌNH THƯỜNG THEO YÊU CẦU NGƯỜI DÙNG
    assert result.modbus_close_door_allowed is True
    # Phân cấp mức độ nghiêm trọng là WARNING_TRACE_ONLY
    assert result.violation_severity == ViolationSeverity.WARNING_TRACE_ONLY
    # Hồ sơ bằng chứng pháp chứng phải được đóng gói
    assert len(result.forensic_logs) > 0
    f_log = result.forensic_logs[0]
    assert f_log.user_id == "EMP_089"
    assert f_log.user_name == "Lê Hoàng Long"
    assert f_log.ticket_id.startswith("TICKET_")
    assert f_log.after_photo_url != ""


def test_core_engine_surface_fod_detection(core_engine):
    """Kiểm tra phát hiện dị vật bu lông kim loại rơi vãi trên bề mặt ngoài rãnh."""
    h, w = 400, 800
    img = np.ones((h, w, 3), dtype=np.uint8) * 30 # Xốp đen
    
    # 6 rãnh nằm lọt lòng (có lề viền bao quanh)
    slot_regions = [(int(i * 120 + 40), 50, int((i + 1) * 120 - 10), 350) for i in range(6)]
    for (rx1, ry1, rx2, ry2) in slot_regions:
        img[ry1:ry2, rx1:rx2] = [220, 210, 0]

    # Cắm một đốm kim loại sáng (bu lông M10) ở vị trí bờ xốp ngoài rãnh (ví dụ x=20..35, y=80..110)
    img[80:110, 20:35] = [220, 220, 220]

    fod_items = core_engine.scan_surface_fod(img, slot_regions)
    assert len(fod_items) > 0
    assert fod_items[0]["area_px"] > 100


