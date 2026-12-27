"""Tray Poka-Yoke Auditor (Trình kiểm định chất lượng Poka-Yoke khay tủ dụng cụ).

Triển khai quy trình kiểm soát 3 Cổng (3-Gatekeeper Inspection Pipeline):
- Cổng 1: Đánh giá Mật độ Màu Khay (Neon Density >= 90% -> VACANT / PASS).
- Cổng 2: Nhận diện Danh tính AI (MobileNetV3 576-D unit embedding vs CSDL SQLite).
- Cổng 3: Đánh giá Khắt khe Vị trí & Kích thước (Kênh xốp -> 104, Hở đuôi > 10% -> 103, Khít -> OCCUPIED).

Bảo đảm 3 Tiêu Chí Vàng:
1. Đúng vị trí (không kênh xốp, không gác chéo bờ rãnh).
2. Đủ số lượng (Bảo toàn: N_occupied + N_vacant == N_nominal).
3. Đúng chủng loại đã đăng ký (không vật lạ 101, không nhầm khay 102).
"""

from typing import Dict, List, Optional, Any
import os
import json
import time
import cv2
import numpy as np

from src.core.types import (
    SlotState,
    SystemVerdict,
    ModbusErrorCode,
    SlotInspectionResult,
    TrayAuditResult,
    SlotProfile,
)
from src.ai_vision.locator.frame_tray_locator import FrameTrayLocator
from src.ai_vision.inspection.color_density_evaluator import ColorDensityEvaluator
from src.ai_vision.inspection.tool_feature_extractor import ToolFeatureExtractor
from src.ai_vision.inspection.adaptive_segmenter import AdaptiveSegmenter
from src.ai_vision.inspection.tolerant_contour_comparator import TolerantContourComparator
from src.system.database.custody_manager import CustodyManager


class TrayPokaYokeAuditor:
    """Bộ kiểm toán Poka-Yoke công nghiệp tích hợp cho Tủ quay cơ khí."""

    def __init__(
        self,
        locator: Optional[FrameTrayLocator] = None,
        evaluator: Optional[ColorDensityEvaluator] = None,
        extractor: Optional[ToolFeatureExtractor] = None,
        comparator: Optional[TolerantContourComparator] = None,
        custody_manager: Optional[CustodyManager] = None,
        config_dir: Optional[str] = None
    ):
        self.locator = locator or FrameTrayLocator()
        self.evaluator = evaluator or ColorDensityEvaluator()
        self.extractor = extractor or ToolFeatureExtractor()
        self.comparator = comparator or TolerantContourComparator()
        self.segmenter = AdaptiveSegmenter()
        self.db = custody_manager or CustodyManager()
        self.config_dir = config_dir or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "config"))
        self.calibrations = self._load_calibrations()

    def _load_calibrations(self) -> Dict[str, Any]:
        calib_file = os.path.join(self.config_dir, "tray_calibration.json")
        if os.path.exists(calib_file):
            try:
                with open(calib_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("calibrations", {})
            except Exception:
                pass
        return {}

    def _resolve_calibration_corners(
        self,
        filename: str,
        tray_id: Optional[str] = None,
        custom_corners: Optional[List[List[int]]] = None
    ) -> Optional[List[List[int]]]:
        if custom_corners and len(custom_corners) == 4:
            return custom_corners

        # Tra cứu theo filename ưu tiên key dài nhất
        sorted_calibs = sorted(self.calibrations.items(), key=lambda x: len(x[0]), reverse=True)
        for key, corners in sorted_calibs:
            if key != "default" and key in filename:
                return corners

        if tray_id and tray_id in self.calibrations:
            return self.calibrations[tray_id]

        return self.calibrations.get("default")

    def audit_tray(
        self,
        image_input: Any,
        tray_id: Optional[str] = None,
        shelf_level: Optional[int] = None,
        expected_slot_count: Optional[int] = None,
        custom_corners: Optional[List[List[int]]] = None,
        tray_profile: Optional[Dict[str, Any]] = None,
        filename: str = "",
        orientation: Optional[str] = None
    ) -> TrayAuditResult:
        """
        Thực hiện toàn bộ quy trình kiểm toán 3 Cổng trên khay.
        """
        start_t = time.perf_counter()

        # 1. Đọc và chuẩn bị ảnh
        if isinstance(image_input, str):
            raw_bgr = cv2.imread(image_input)
            if raw_bgr is None:
                raise ValueError(f"Không thể đọc ảnh: {image_input}")
            if not filename:
                filename = os.path.basename(image_input)
        else:
            raw_bgr = image_input
            if not filename:
                filename = "audit_frame.jpg"

        # 2. Xác định cấu hình khay
        resolved_tray_id = tray_id or "khay_co_le_8_19mm"
        if shelf_level and not tray_id:
            frame_info = self.db.get_frame_by_shelf(shelf_level)
            if frame_info:
                trays = self.db.get_trays_by_frame(frame_info["frame_id"])
                if trays:
                    resolved_tray_id = trays[0]["tray_id"]

        # Nạp tray_profile từ file nếu chưa có
        if tray_profile is None:
            prof_path = os.path.join(self.config_dir, "tray_profiles", f"{resolved_tray_id}.json")
            if os.path.exists(prof_path):
                try:
                    with open(prof_path, "r", encoding="utf-8") as f:
                        tray_profile = json.load(f)
                except Exception:
                    pass

        # 3. Định vị và nắn phẳng 2D Top-Down (800x400)
        corners = self._resolve_calibration_corners(
            filename=filename, tray_id=resolved_tray_id, custom_corners=custom_corners
        )
        if corners is None and tray_profile and "calibration_corners" in tray_profile:
            corners = tray_profile["calibration_corners"]

        rectified_bgr, _, _ = self.locator.locate_tray(raw_bgr, preset_corners=corners)
        rh, rw = rectified_bgr.shape[:2]

        # 4. Trích xuất mặt nạ màu Neon của khay
        neon_mask = self.evaluator.extract_tray_color_mask(rectified_bgr)

        # 5. Xác định danh sách hốc rãnh
        slot_count = expected_slot_count or (tray_profile.get("slot_count") if tray_profile else 6)
        if slot_count <= 0:
            slot_count = 6

        # Lấy danh mục dao cụ đã đăng ký từ CSDL
        catalog = self.db.get_registered_catalog()
        if tray_profile and "slots" in tray_profile:
            for s_cfg in tray_profile["slots"]:
                s_uid = s_cfg.get("tool_uid")
                if s_uid and (s_uid not in catalog or catalog[s_uid].get("embedding") is None):
                    catalog[s_uid] = {
                        "name": s_cfg.get("tool_name", s_uid),
                        "embedding": s_cfg.get("master_embedding"),
                        "tray_id": resolved_tray_id,
                        "frame_id": "FR_01",
                        "slot_index": s_cfg.get("slot_index", 1) - 1,
                        "nominal_size": s_cfg.get("nominal_size_mm", 0.0)
                    }

        allowed_skus = [sku for sku, m in catalog.items() if m.get("tray_id") == resolved_tray_id]
        if not allowed_skus and catalog:
            allowed_skus = list(catalog.keys())

        # Xác định hướng hốc: ưu tiên tham số truyền vào -> tray_profile -> mặc định "vertical"
        resolved_orientation = (
            orientation
            or (tray_profile.get("orientation") if tray_profile else None)
            or "vertical"
        ).lower()

        # Chia lưới hốc rãnh (tự thích ứng Hốc Dọc, Hốc Ngang, hoặc Tọa độ tự do)
        w_step = float(rw) / float(slot_count)
        h_step = float(rh) / float(slot_count)
        slot_results: List[SlotInspectionResult] = []

        primary_error_code = ModbusErrorCode.NORMAL_OK
        first_error_msg = ""

        for s_idx in range(slot_count):
            custom_slot_cfg = None
            if tray_profile and "slots" in tray_profile:
                for s in tray_profile["slots"]:
                    if s.get("slot_index") == (s_idx + 1):
                        custom_slot_cfg = s
                        break

            if custom_slot_cfg and "polygon_coords" in custom_slot_cfg:
                poly_coords = [tuple(p) for p in custom_slot_cfg["polygon_coords"]]
                pts = np.array(poly_coords)
                rx1, ry1 = int(pts[:, 0].min()), int(pts[:, 1].min())
                rx2, ry2 = int(pts[:, 0].max()), int(pts[:, 1].max())
            elif custom_slot_cfg and "bbox" in custom_slot_cfg:
                bx, by, bw, bh = custom_slot_cfg["bbox"]
                rx1, ry1, rx2, ry2 = int(bx), int(by), int(bx + bw), int(by + bh)
                poly_coords = [(rx1, ry1), (rx2, ry1), (rx2, ry2), (rx1, ry2)]
            elif resolved_orientation == "horizontal":
                # Hốc nằm ngang: chia theo hàng từ trên xuống dưới
                ry1 = int(s_idx * h_step)
                ry2 = int((s_idx + 1) * h_step)
                rx1 = 0
                rx2 = rw
                poly_coords = [
                    (0, ry1),
                    (rw, ry1),
                    (rw, ry2),
                    (0, ry2)
                ]
            else:
                # Hốc thẳng đứng: chia theo cột từ trái sang phải
                rx1 = int(s_idx * w_step)
                rx2 = int((s_idx + 1) * w_step)
                ry1 = 0
                ry2 = rh
                poly_coords = [
                    (rx1, 0),
                    (rx2, 0),
                    (rx2, rh),
                    (rx1, rh)
                ]

            expected_sku = f"{resolved_tray_id}_SLOT_{s_idx+1:02d}"
            nominal_area = int((rx2 - rx1) * (ry2 - ry1))

            profile = SlotProfile(
                slot_index=s_idx + 1,
                expected_sku=expected_sku,
                polygon_coords=poly_coords,
                nominal_area_px=nominal_area,
                empty_threshold_ratio=0.90,
                max_occupied_exposure=0.20,
                max_tail_exposure=0.20
            )

            # CỔNG 1: Đo lường Mật độ Màu Khay
            color_metrics = self.evaluator.evaluate_slot(
                rectified_bgr=rectified_bgr,
                color_mask=neon_mask,
                profile=profile
            )
            # Nếu khay hoàn toàn không có màu Neon đáy (khay nhôm / kim loại): dùng bộ phân tích tự thích nghi
            if np.count_nonzero(neon_mask) < 1000:
                slot_analysis = self.segmenter.analyze_slot(
                    rectified_bgr=rectified_bgr,
                    x_start=rx1,
                    x_end=rx2,
                    cavity_mask=neon_mask
                )
                if slot_analysis["is_empty"]:
                    color_metrics.is_empty = True

            # Nếu rãnh trống -> Hốc rãnh trống (Đang mượn hợp lệ)
            if color_metrics.is_empty:
                slot_results.append(SlotInspectionResult(
                    slot_index=s_idx + 1,
                    expected_sku=expected_sku,
                    state=SlotState.VACANT,
                    color_metrics=color_metrics,
                    slot_verdict=SystemVerdict.PASS,
                    error_message="Hốc trống (Dụng cụ đang mượn hợp lệ)"
                ))
                continue

            # CỔNG 3 (TIÊN QUYẾT): Đánh giá Khắt khe Vị trí & Kích thước Hình học (Deterministic Ground Truth)
            if color_metrics.is_tilted:
                state = SlotState.TILTED_MISALIGNED
                verdict = SystemVerdict.FAIL
                err_msg = "Dụng cụ bị kênh xốp / đặt lệch gác lên bờ rãnh"
                if primary_error_code == ModbusErrorCode.NORMAL_OK:
                    primary_error_code = ModbusErrorCode.TILTED_MISALIGNED
                    first_error_msg = err_msg

                slot_results.append(SlotInspectionResult(
                    slot_index=s_idx + 1,
                    expected_sku=expected_sku,
                    state=state,
                    color_metrics=color_metrics,
                    slot_verdict=verdict,
                    error_message=err_msg
                ))
                continue

            if not color_metrics.size_matched:
                state = SlotState.WRONG_SLOT_SIZE
                verdict = SystemVerdict.FAIL
                err_msg = f"Cắm nhầm cỡ dao cụ: hở {color_metrics.tail_exposed_ratio * 100:.1f}% đuôi rãnh"
                if primary_error_code == ModbusErrorCode.NORMAL_OK:
                    primary_error_code = ModbusErrorCode.WRONG_SLOT_SIZE
                    first_error_msg = err_msg

                slot_results.append(SlotInspectionResult(
                    slot_index=s_idx + 1,
                    expected_sku=expected_sku,
                    state=state,
                    color_metrics=color_metrics,
                    slot_verdict=verdict,
                    error_message=err_msg
                ))
                continue

            # CỔNG 2: Nhận diện Danh tính bằng AI Feature Vector (Khi đã khít rãnh hình học)
            tool_crop = rectified_bgr[ry1:ry2, rx1:rx2]
            identity_metrics = self.extractor.identify_tool(
                tool_crop_bgr=tool_crop,
                registered_catalogs=catalog,
                allowed_tray_skus=allowed_skus
            )

            # Kiểm tra vật lạ / chưa đăng ký
            if not identity_metrics.is_registered:
                state = SlotState.UNKNOWN_OBJECT
                verdict = SystemVerdict.FAIL
                err_msg = f"Phát hiện vật lạ / chưa đăng ký (Sim: {identity_metrics.similarity_score:.2f})"
                if primary_error_code == ModbusErrorCode.NORMAL_OK:
                    primary_error_code = ModbusErrorCode.UNKNOWN_OBJECT
                    first_error_msg = err_msg

                slot_results.append(SlotInspectionResult(
                    slot_index=s_idx + 1,
                    expected_sku=expected_sku,
                    state=state,
                    color_metrics=color_metrics,
                    identity_metrics=identity_metrics,
                    slot_verdict=verdict,
                    error_message=err_msg
                ))
                continue

            # Kiểm tra để nhầm khay
            if not identity_metrics.belongs_to_this_tray:
                state = SlotState.WRONG_TRAY
                verdict = SystemVerdict.FAIL
                err_msg = f"Dụng cụ {identity_metrics.matched_sku} thuộc khay khác, đặt nhầm khay"
                if primary_error_code == ModbusErrorCode.NORMAL_OK:
                    primary_error_code = ModbusErrorCode.WRONG_TRAY
                    first_error_msg = err_msg

                slot_results.append(SlotInspectionResult(
                    slot_index=s_idx + 1,
                    expected_sku=expected_sku,
                    state=state,
                    color_metrics=color_metrics,
                    identity_metrics=identity_metrics,
                    slot_verdict=verdict,
                    error_message=err_msg
                ))
                continue

            state = SlotState.OCCUPIED
            verdict = SystemVerdict.PASS
            err_msg = "Đúng vị trí, đúng kích thước, đúng chủng loại"

            slot_results.append(SlotInspectionResult(
                slot_index=s_idx + 1,
                expected_sku=expected_sku,
                state=state,
                color_metrics=color_metrics,
                identity_metrics=identity_metrics,
                slot_verdict=verdict,
                error_message=err_msg
            ))

        # 6. Đánh giá 3 Tiêu Chí Vàng
        detected_occupied = sum(1 for s in slot_results if s.state == SlotState.OCCUPIED)
        detected_vacant = sum(1 for s in slot_results if s.state == SlotState.VACANT)
        invalid_count = sum(1 for s in slot_results if not s.is_valid)

        # Tiêu chí 1: Đúng vị trí (không kênh xốp, không cắm nhầm cỡ)
        c1_position_ok = all(
            s.state not in [SlotState.TILTED_MISALIGNED, SlotState.WRONG_SLOT_SIZE]
            for s in slot_results
        )

        # Tiêu chí 2: Đủ số lượng (Bảo toàn)
        c2_quantity_ok = (detected_occupied + detected_vacant == slot_count)

        # Tiêu chí 3: Đúng chủng loại (không vật lạ, không nhầm khay)
        c3_identity_ok = all(
            s.state not in [SlotState.UNKNOWN_OBJECT, SlotState.WRONG_TRAY]
            for s in slot_results
        )

        # Phán quyết toàn khay
        is_pass = (c1_position_ok and c2_quantity_ok and c3_identity_ok and invalid_count == 0)
        overall_verdict = SystemVerdict.PASS if is_pass else SystemVerdict.FAIL

        if is_pass:
            status_message = "Toàn bộ khay đạt chuẩn Poka-Yoke. Cửa tủ được phép đóng an toàn."
            modbus_error_code = int(ModbusErrorCode.NORMAL_OK)
        else:
            status_message = f"Phát hiện vi phạm Poka-Yoke: {first_error_msg}. Khóa chặt cửa tủ Vitme!"
            modbus_error_code = int(primary_error_code)

        elapsed_ms = round((time.perf_counter() - start_t) * 1000.0, 2)

        return TrayAuditResult(
            tray_id=resolved_tray_id,
            frame_id="FR_01",
            verdict=overall_verdict,
            criterion_1_position_ok=c1_position_ok,
            criterion_2_quantity_ok=c2_quantity_ok,
            criterion_3_identity_ok=c3_identity_ok,
            nominal_capacity=slot_count,
            detected_occupied=detected_occupied,
            detected_vacant=detected_vacant,
            invalid_count=invalid_count,
            slots_detail=slot_results,
            modbus_close_door_allowed=is_pass,
            modbus_error_code=modbus_error_code,
            status_message=status_message,
            execution_time_ms=elapsed_ms
        )
