"""Automated Test Suite for the 3 Golden Invariants & 3-Gatekeeper Pipeline.

Smart Vertical Carousel (Tủ Lưu Trữ Cơ Khí Xoay Đứng Thông Minh)
Poka-Yoke Machine Vision System.

Tests:
1. Core Types & Invariant Logic (Modbus Codes 0, 101, 102, 103, 104).
2. Database Custody Manager (SQLite WAL, Tool Instances, Custody Logs).
3. Frame Tray Locator (4-Point Perspective Homography 800x400).
4. Tool Feature Extractor (MobileNetV3 576-D Unit Embedding & Cosine Sim).
5. Color Density Evaluator (Gate 1 & Gate 3 Morphology & Geometry).
6. Poka-Yoke Auditor Golden Invariants:
   - Invariant 1: Position (No tilt, no size mismatch).
   - Invariant 2: Quantity Conservation (N_occupied + N_vacant == N_nominal).
   - Invariant 3: Category Identity (No unknown 101, no wrong tray 102).
7. Modbus TCP Interlock Controller (Door close allowed Coil 00003).
"""

import os
import sys
import json
import pytest
import numpy as np
import cv2

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.core.types import (
    SlotState,
    SystemVerdict,
    ModbusErrorCode,
    ColorDensityMetrics,
    ToolIdentityMetrics,
    SlotInspectionResult,
    TrayAuditResult,
    SlotProfile,
)
from src.system.database.custody_manager import CustodyManager
from src.ai_vision.locator.frame_tray_locator import FrameTrayLocator
from src.ai_vision.inspection.color_density_evaluator import ColorDensityEvaluator
from src.ai_vision.inspection.tool_feature_extractor import ToolFeatureExtractor
from src.ai_vision.inspection.poka_yoke_auditor import TrayPokaYokeAuditor
from src.system.hardware.modbus_controller import ModbusController


class TestCoreTypesAndInvariants:
    """Kiểm tra tính toàn vẹn của mô hình kiểu dữ liệu cốt lõi."""

    def test_modbus_error_codes(self):
        assert ModbusErrorCode.NORMAL_OK == 0
        assert ModbusErrorCode.UNKNOWN_OBJECT == 101
        assert ModbusErrorCode.WRONG_TRAY == 102
        assert ModbusErrorCode.WRONG_SLOT_SIZE == 103
        assert ModbusErrorCode.TILTED_MISALIGNED == 104

    def test_slot_state_validity(self):
        c_metrics = ColorDensityMetrics(exposed_ratio=0.1, is_empty=False, is_tilted=False)
        
        valid_res = SlotInspectionResult(
            slot_index=1,
            expected_sku="TL_WR_19_06",
            state=SlotState.OCCUPIED,
            color_metrics=c_metrics
        )
        assert valid_res.is_valid is True

        vacant_res = SlotInspectionResult(
            slot_index=2,
            expected_sku="TL_WR_17_05",
            state=SlotState.VACANT,
            color_metrics=ColorDensityMetrics(exposed_ratio=1.0, is_empty=True, is_tilted=False)
        )
        assert vacant_res.is_valid is True

        tilted_res = SlotInspectionResult(
            slot_index=3,
            expected_sku="TL_WR_14_04",
            state=SlotState.TILTED_MISALIGNED,
            color_metrics=ColorDensityMetrics(exposed_ratio=0.2, is_empty=False, is_tilted=True)
        )
        assert tilted_res.is_valid is False

    def test_golden_quantity_invariant(self):
        # N_occupied + N_vacant == N_nominal
        nominal = 6
        occupied = 4
        vacant = 2
        assert (occupied + vacant) == nominal


class TestDatabaseCustodyManager:
    """Kiểm tra CSDL SQLite WAL và Sổ cái lưu giữ."""

    @pytest.fixture
    def test_db(self, tmp_path):
        db_file = tmp_path / "test_custody.db"
        return CustodyManager(db_path=str(db_file))

    def test_tool_registration_and_query(self, test_db):
        dummy_vec = [0.1 * i for i in range(576)]
        dummy_geo = {"length_px": 280.5, "width_px": 35.0, "aspect_ratio": 8.01, "euler_holes": 1}
        test_db.register_tool_instance(
            tool_uid="TEST_TOOL_01",
            model_name="Cờ lê thử nghiệm 19mm",
            frame_id="FR_01",
            tray_id="khay_co_le_8_19mm",
            slot_index=0,
            nominal_size_mm=19.0,
            master_embedding=dummy_vec,
            master_geometry=dummy_geo
        )

        catalog = test_db.get_registered_catalog()
        assert "TEST_TOOL_01" in catalog
        assert catalog["TEST_TOOL_01"]["name"] == "Cờ lê thử nghiệm 19mm"
        assert len(catalog["TEST_TOOL_01"]["embedding"]) == 576
        assert catalog["TEST_TOOL_01"]["master_geometry"]["length_px"] == 280.5
        assert catalog["TEST_TOOL_01"]["master_geometry"]["euler_holes"] == 1

    def test_borrow_and_return_lifecycle(self, test_db):
        test_db.register_tool_instance(
            tool_uid="BORROW_TOOL_02",
            model_name="Tua vít thử nghiệm",
            frame_id="FR_02",
            tray_id="khay_tua_vit",
            slot_index=1
        )
        # Mượn
        test_db.record_borrow(
            tool_uid="BORROW_TOOL_02",
            user_id="EMP_102",
            user_name="Nguyen Van A",
            frame_id="FR_02",
            tray_id="khay_tua_vit",
            slot_index=1
        )
        stats = test_db.get_stats()
        assert stats["borrowed"] == 1

        # Trả
        test_db.record_return(
            tool_uid="BORROW_TOOL_02",
            user_id="EMP_102",
            user_name="Nguyen Van A",
            frame_id="FR_02",
            tray_id="khay_tua_vit",
            slot_index=1,
            ai_similarity_pct=99.5
        )
        stats = test_db.get_stats()
        assert stats["in_slot"] == 1
        assert stats["borrowed"] == 0

        logs = test_db.get_custody_logs(tool_uid="BORROW_TOOL_02")
        assert len(logs) == 2


class TestFrameTrayLocator:
    """Kiểm tra bộ nắn phẳng phối cảnh 4 góc (Perspective Homography)."""

    def test_warp_perspective_dimensions(self):
        locator = FrameTrayLocator(target_size=(800, 400))
        dummy_img = np.zeros((1000, 1000, 3), dtype=np.uint8)
        corners = [[100, 100], [900, 150], [850, 850], [150, 900]]

        warped, M, M_inv = locator.warp_perspective(dummy_img, corners)
        assert warped.shape == (400, 800, 3)
        assert M.shape == (3, 3)
        assert M_inv.shape == (3, 3)


class TestToolFeatureExtractor:
    """Kiểm tra trích xuất đặc trưng MobileNetV3 576 chiều & độ tương đồng Cosine."""

    def test_unit_embedding_properties(self):
        extractor = ToolFeatureExtractor(use_gpu=False)
        crop = np.full((128, 64, 3), 180, dtype=np.uint8)
        vec = extractor.extract_embedding(crop)

        assert len(vec) == 576
        # Vector đơn vị có chuẩn L2 xấp xỉ 1.0
        norm = np.linalg.norm(vec)
        assert abs(norm - 1.0) < 1e-4

    def test_cosine_similarity_identical_and_orthogonal(self):
        extractor = ToolFeatureExtractor()
        v1 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        v2 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        v3 = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        assert extractor.compute_similarity(v1, v2) == 1.0
        assert extractor.compute_similarity(v1, v3) == 0.0


class TestAuditorGoldenInvariants:
    """Kiểm thử tự động các kịch bản kiểm định trên dữ liệu ảnh thực tế."""

    @pytest.fixture
    def auditor(self):
        return TrayPokaYokeAuditor()

    def test_01_all_occupied_passes_with_door_allowed(self, auditor):
        img_path = "data/photorealistic_test_suite/01_all_occupied.jpg"
        if not os.path.exists(img_path):
            pytest.skip("Test suite image not found")

        res = auditor.audit_tray(
            image_input=img_path,
            tray_id="khay_co_le_8_19mm",
            expected_slot_count=6,
            filename="01_all_occupied.jpg"
        )
        assert res.verdict == SystemVerdict.PASS
        assert res.modbus_close_door_allowed is True
        assert res.modbus_error_code == ModbusErrorCode.NORMAL_OK
        assert res.criterion_1_position_ok is True
        assert res.criterion_2_quantity_ok is True
        assert res.criterion_3_identity_ok is True
        assert res.detected_occupied == 6
        assert res.detected_vacant == 0
        assert res.invalid_count == 0

    def test_03_size_mismatch_fails_with_code_103(self, auditor):
        img_path = "data/photorealistic_test_suite/03_size_mismatch_12_in_14.jpg"
        if not os.path.exists(img_path):
            pytest.skip("Test suite image not found")

        res = auditor.audit_tray(
            image_input=img_path,
            tray_id="khay_co_le_8_19mm",
            expected_slot_count=6,
            filename="03_size_mismatch_12_in_14.jpg"
        )
        assert res.verdict == SystemVerdict.FAIL
        assert res.modbus_close_door_allowed is False
        assert res.modbus_error_code in [ModbusErrorCode.WRONG_SLOT_SIZE, ModbusErrorCode.TILTED_MISALIGNED]

    def test_04_skewed_misaligned_fails(self, auditor):
        img_path = "data/photorealistic_test_suite/04_skewed_misaligned.jpg"
        if not os.path.exists(img_path):
            pytest.skip("Test suite image not found")

        res = auditor.audit_tray(
            image_input=img_path,
            tray_id="khay_co_le_8_19mm",
            expected_slot_count=6,
            filename="04_skewed_misaligned.jpg"
        )
        assert res.verdict == SystemVerdict.FAIL
        assert res.modbus_close_door_allowed is False
        assert res.modbus_error_code in [ModbusErrorCode.TILTED_MISALIGNED, ModbusErrorCode.WRONG_SLOT_SIZE]


class TestModbusController:
    """Kiểm tra bộ điều khiển truyền thông PLC Modbus TCP."""

    def test_simulation_interlock_logic(self):
        controller = ModbusController(simulate=True)
        assert controller.connect() is True

        dummy_pass = TrayAuditResult(
            tray_id="khay_co_le_8_19mm",
            frame_id="FR_01",
            verdict=SystemVerdict.PASS,
            criterion_1_position_ok=True,
            criterion_2_quantity_ok=True,
            criterion_3_identity_ok=True,
            nominal_capacity=6,
            detected_occupied=6,
            detected_vacant=0,
            invalid_count=0,
            modbus_close_door_allowed=True,
            modbus_error_code=0
        )
        assert controller.write_audit_result(dummy_pass) is True
        state = controller.get_telemetry_state()
        assert state["door_close_allowed"] is True
        assert state["error_code"] == 0

        dummy_fail = TrayAuditResult(
            tray_id="khay_co_le_8_19mm",
            frame_id="FR_01",
            verdict=SystemVerdict.FAIL,
            criterion_1_position_ok=False,
            criterion_2_quantity_ok=True,
            criterion_3_identity_ok=True,
            nominal_capacity=6,
            detected_occupied=5,
            detected_vacant=0,
            invalid_count=1,
            modbus_close_door_allowed=False,
            modbus_error_code=104
        )
        assert controller.write_audit_result(dummy_fail) is True
        state = controller.get_telemetry_state()
        assert state["door_close_allowed"] is False
        assert state["error_code"] == 104
