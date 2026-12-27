"""Legacy audit engine kept for existing compatibility consumers/tests.

The current profile core is kiểm_tra_theo_setup, reached via DịchVụThịGiác.
This legacy engine still reads inventory metadata and optionally writes evidence:
- Input: InspectionRequest (Raw Image, Tray ID, OperatorContext, Config)
- Processing: Homography 2D -> Surface FOD -> Photometric Segmentation -> 3-Gatekeeper Pipeline -> Conservation Law -> Soft Audit Forensic Classification
- Output: TrayAuditResult (Deterministic verdict, telemetry, exact metrics, forensic log records)
"""

from typing import Dict, List, Optional, Tuple, Any
import os
import json
import time
import cv2
import numpy as np

from src.core.types import (
    SlotState,
    SystemVerdict,
    ModbusErrorCode,
    ViolationSeverity,
    InspectionRequest,
    ForensicLogRecord,
    ColorDensityMetrics,
    SlotInspectionResult,
    TrayAuditResult,
)
from src.ai_vision.locator.frame_tray_locator import FrameTrayLocator
from src.ai_vision.inspection.color_density_evaluator import ColorDensityEvaluator
from src.ai_vision.inspection.tool_feature_extractor import ToolFeatureExtractor
from src.ai_vision.inspection.adaptive_segmenter import AdaptiveSegmenter
from src.ai_vision.inspection.tolerant_contour_comparator import (
    TolerantContourComparator,
    GoldenBaselineProfile,
    FeedbackTier,
)
from src.system.database.custody_manager import CustodyManager


class AuditCoreEngine:
    """Bộ Lõi Độc Lập kiểm toán vật tư cơ khí và phân cấp an toàn pháp chứng."""

    def __init__(
        self,
        db_path: Optional[str] = None,
        config_dir: Optional[str] = None,
        evidence_dir: Optional[str] = None,
        use_gpu: bool = False,
        persist_legacy_evidence: bool = False,
    ):
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        self.config_dir = config_dir or os.path.join(base_dir, "config")
        self.evidence_dir = evidence_dir or os.path.join(base_dir, "data", "evidence")
        self.persist_legacy_evidence = bool(persist_legacy_evidence)
        if self.persist_legacy_evidence:
            os.makedirs(self.evidence_dir, exist_ok=True)

        self.db = CustodyManager(db_path=db_path)
        self.locator = FrameTrayLocator(target_size=(800, 400))
        self.evaluator = ColorDensityEvaluator(neon_hsv_lower=(80, 100, 70), neon_hsv_upper=(130, 255, 255))
        self.segmenter = AdaptiveSegmenter()
        self.extractor = ToolFeatureExtractor(use_gpu=use_gpu)
        self.contour_comparator = TolerantContourComparator(
            default_tolerance_px=5, # Hành lang dung sai +/- 2mm
            green_threshold=0.88,
            yellow_threshold=0.60
        )

        # Nạp bảng hiệu chuẩn 4 góc
        self.calibrations = {}
        calib_path = os.path.join(self.config_dir, "tray_calibration.json")
        if os.path.exists(calib_path):
            try:
                with open(calib_path, "r", encoding="utf-8") as f:
                    self.calibrations = json.load(f).get("calibrations", {})
            except Exception:
                pass

    def resolve_corners(
        self,
        tray_id: Optional[str] = None,
        custom_corners: Optional[List[List[int]]] = None,
        sample_filename: Optional[str] = None
    ) -> List[List[int]]:
        """Tra cứu tọa độ 4 điểm góc nắn phối cảnh theo cơ chế phân cấp."""
        if custom_corners and len(custom_corners) == 4:
            return custom_corners

        if tray_id:
            try:
                with self.db._get_connection() as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT frame_id, corners_json FROM trays WHERE tray_id = ?", (tray_id,))
                    t_row = cur.fetchone()
                    if t_row and t_row["corners_json"]:
                        pts = json.loads(t_row["corners_json"])
                        if isinstance(pts, list) and len(pts) == 4:
                            return pts
                    if t_row and t_row["frame_id"]:
                        cur.execute("SELECT relative_tray_layout FROM frames WHERE frame_id = ?", (t_row["frame_id"],))
                        f_row = cur.fetchone()
                        if f_row and f_row["relative_tray_layout"]:
                            f_pts = json.loads(f_row["relative_tray_layout"])
                            if isinstance(f_pts, list) and len(f_pts) == 4:
                                return f_pts
            except Exception:
                pass

        if tray_id and tray_id in self.calibrations:
            pts = self.calibrations[tray_id]
            if isinstance(pts, list) and len(pts) == 4:
                return pts

        if sample_filename:
            clean_fn = os.path.basename(sample_filename)
            sorted_calibs = sorted(self.calibrations.items(), key=lambda x: len(x[0]), reverse=True)
            for k, pts in sorted_calibs:
                if k != "default" and k in clean_fn:
                    if isinstance(pts, list) and len(pts) == 4:
                        return pts

        raise ValueError("Không có hiệu chuẩn khay hợp lệ; cần profile hoặc góc đã xác định, không dùng tọa độ mặc định.")

    def scan_surface_fod(
        self,
        rectified_bgr: np.ndarray,
        slot_regions: List[Tuple[int, int, int, int]]
    ) -> List[Dict[str, Any]]:
        """Quét tìm dị vật bu lông, mảnh vụn kim loại (FOD) rơi vãi ngoài rãnh trên bề mặt khay."""
        h, w = rectified_bgr.shape[:2]
        surface_mask = np.ones((h, w), dtype=np.uint8) * 255
        for (rx1, ry1, rx2, ry2) in slot_regions:
            surface_mask[max(0, ry1):min(h, ry2), max(0, rx1):min(w, rx2)] = 0

        surface_mask[:15, :] = 0
        surface_mask[-15:, :] = 0
        surface_mask[:, :15] = 0
        surface_mask[:, -15:] = 0

        hsv = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2HSV)
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]
        metal_candidates = cv2.inRange(sat, 0, 35) & cv2.inRange(val, 130, 255)
        isolated_metal = cv2.bitwise_and(metal_candidates, surface_mask)

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        clean_metal = cv2.morphologyEx(isolated_metal, cv2.MORPH_OPEN, kernel)

        cnts, _ = cv2.findContours(clean_metal, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detected_fod = []
        for c in cnts:
            area = cv2.contourArea(c)
            if 150 <= area <= 3000:
                bx, by, bw, bh = cv2.boundingRect(c)
                detected_fod.append({
                    "bbox": [int(bx), int(by), int(bw), int(bh)],
                    "area_px": float(area),
                    "centroid": [int(bx + bw / 2), int(by + bh / 2)]
                })

        return detected_fod

    def render_contour_fitting_overlay(
        self,
        warped_bgr: np.ndarray,
        slot_details: List[SlotInspectionResult]
    ) -> np.ndarray:
        """Tạo ảnh overlay chuyên sâu so khớp lồng 2 viền: Viền Hốc Chuẩn (Cyan) vs Viền Vật Thể (Green/Red)."""
        overlay = warped_bgr.copy()
        h, w = overlay.shape[:2]

        for s in slot_details:
            s_idx = s.slot_index
            # 1. Vẽ Hành Lang Dung Sai +/- 2mm (Tolerance Band) & Viền Hốc Chuẩn (Golden Pocket Contour)
            if s.pocket_contour and len(s.pocket_contour) >= 3:
                pocket_pts = np.array(s.pocket_contour, dtype=np.int32).reshape((-1, 1, 2))
                
                # Vẽ dải hành lang dung sai +/- 2mm (bề rộng 11px mờ)
                band_overlay = overlay.copy()
                cv2.polylines(band_overlay, [pocket_pts], isClosed=True, color=(255, 230, 100), thickness=11, lineType=cv2.LINE_AA)
                cv2.addWeighted(band_overlay, 0.25, overlay, 0.75, 0, overlay)
                
                # Vẽ tim viền hốc chuẩn C_pocket - Màu Cyan rực rỡ
                cv2.polylines(overlay, [pocket_pts], isClosed=True, color=(255, 210, 0), thickness=2, lineType=cv2.LINE_AA)

            # 2. Vẽ Viền Vật Thể Thực Tế (Tool Contour)
            if s.tool_contour and len(s.tool_contour) >= 3:
                tool_pts = np.array(s.tool_contour, dtype=np.int32).reshape((-1, 1, 2))
                if s.state == SlotState.TILTED_MISALIGNED:
                    # Kênh xốp / Đặt lệch tràn bờ: Vẽ viền ĐỎ RỰC cảnh báo nguy hiểm cơ học
                    cv2.polylines(overlay, [tool_pts], isClosed=True, color=(0, 0, 255), thickness=3, lineType=cv2.LINE_AA)
                    # Chấm các điểm tràn bờ ngoài đa giác hốc
                    if s.pocket_contour and len(s.pocket_contour) >= 3:
                        p_poly = np.array(s.pocket_contour, dtype=np.int32)
                        for pt in s.tool_contour[::max(1, len(s.tool_contour) // 30)]:
                            if cv2.pointPolygonTest(p_poly, (float(pt[0]), float(pt[1])), True) < -5.0:
                                cv2.circle(overlay, (int(pt[0]), int(pt[1])), 4, (0, 0, 255), -1, cv2.LINE_AA)
                elif s.state == SlotState.WRONG_SLOT_SIZE:
                    # Cắm nhầm cỡ dao: Viền VÀNG CAM
                    cv2.polylines(overlay, [tool_pts], isClosed=True, color=(0, 165, 255), thickness=2, lineType=cv2.LINE_AA)
                elif s.state == SlotState.OCCUPIED:
                    # Đặt khít lọt lòng: Viền XANH LÁ
                    cv2.polylines(overlay, [tool_pts], isClosed=True, color=(0, 255, 100), thickness=2, lineType=cv2.LINE_AA)
                else:
                    # Vật lạ / Khác loại: Viền TÍM
                    cv2.polylines(overlay, [tool_pts], isClosed=True, color=(255, 0, 255), thickness=2, lineType=cv2.LINE_AA)

            # 3. Vẽ nhãn HUD trên từng hốc (Hiển thị In-Band Ratio và Trạng Thái)
            if s.pocket_contour:
                min_x = min(pt[0] for pt in s.pocket_contour)
                min_y = min(pt[1] for pt in s.pocket_contour)
                if s.state == SlotState.TILTED_MISALIGNED:
                    if s.spillover_ratio > 0.05:
                        badge_text = f"S#{s_idx} TRAN ({s.spillover_ratio*100:.0f}%)"
                    else:
                        badge_text = f"S#{s_idx} LECH ({s.tilt_angle_deg:.0f}deg)"
                    badge_col = (0, 0, 255)
                elif s.state == SlotState.WRONG_SLOT_SIZE:
                    badge_text = f"S#{s_idx} HO ({s.color_metrics.tail_exposed_ratio*100:.0f}%)"
                    badge_col = (0, 165, 255)
                elif s.state == SlotState.VACANT:
                    badge_text = f"S#{s_idx} TRONG"
                    badge_col = (200, 200, 200)
                elif s.state == SlotState.OCCUPIED:
                    badge_text = f"S#{s_idx} IN-BAND ({s.in_band_ratio*100:.0f}%)"
                    badge_col = (0, 255, 100)
                else:
                    badge_text = f"S#{s_idx} LA"
                    badge_col = (255, 0, 255)

                cv2.putText(overlay, badge_text, (max(5, min_x), max(18, min_y - 6)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.38, badge_col, 1, cv2.LINE_AA)

        return overlay

    def process(self, request: InspectionRequest) -> TrayAuditResult:
        """Thực hiện toàn bộ quy trình kiểm toán phân tầng xác định."""
        start_t = time.perf_counter()

        # 1. Đọc ảnh thô
        if isinstance(request.raw_image_bgr, str):
            raw_bgr = cv2.imread(request.raw_image_bgr)
            if raw_bgr is None:
                raise ValueError(f"Không thể đọc ảnh từ đường dẫn: {request.raw_image_bgr}")
            sample_fn = os.path.basename(request.raw_image_bgr)
        elif isinstance(request.raw_image_bgr, np.ndarray):
            raw_bgr = request.raw_image_bgr
            sample_fn = "stream_frame.jpg"
        else:
            raise ValueError("raw_image_bgr phải là numpy.ndarray hoặc đường dẫn tệp ảnh hợp lệ!")

        tray_id = request.tray_id
        frame_id = "FR_01"
        slot_count = 6
        tray_meta = self.db.get_tray(tray_id)
        if tray_meta:
            frame_id = tray_meta.get("frame_id", frame_id)
            slot_count = tray_meta.get("slot_count", slot_count)
            if not request.orientation and tray_meta.get("orientation"):
                request.orientation = tray_meta.get("orientation")

        custom_slots = request.custom_slots
        if not custom_slots and tray_meta and tray_meta.get("custom_slots_json"):
            try:
                custom_slots = json.loads(tray_meta["custom_slots_json"])
            except Exception:
                custom_slots = []

        if custom_slots:
            slot_count = len(custom_slots)
        if request.expected_slot_count:
            slot_count = request.expected_slot_count

        resolved_orientation = (request.orientation or "vertical").lower()

        # 2. Bước 0: Nắn phẳng phối cảnh 2D Homography (800x400)
        corners = self.resolve_corners(
            tray_id=tray_id,
            custom_corners=request.custom_corners,
            sample_filename=sample_fn
        )
        warped_bgr, _, _ = self.locator.warp_perspective(raw_bgr, corners)
        h_w, w_w = warped_bgr.shape[:2]

        # 3. Bước 1: Trắc quang bóc tách vật liệu
        neon_mask = self.evaluator.extract_tray_color_mask(warped_bgr)
        tool_mask = self.evaluator.extract_tool_material_mask(warped_bgr, neon_mask)
        tool_mask[:35, :] = 0; tool_mask[365:, :] = 0
        tool_mask[:, :25] = 0; tool_mask[:, -25:] = 0

        total_neon_px = int(np.count_nonzero(neon_mask))
        total_tray_area = float(h_w * w_w)
        is_entire_tray_empty = bool((float(total_neon_px) / total_tray_area) >= 0.70)

        # 4. Xác định danh mục và phân vị gán dao cụ
        catalog = self.db.get_registered_catalog()
        allowed_skus = [sku for sku, m in catalog.items() if m.get("tray_id") == tray_id]
        if not allowed_skus:
            allowed_skus = list(catalog.keys())

        slot_assignment_map = {}
        # Ưu tiên bản ghi có master_geometry và tên TOOL_SLOT chuẩn
        sorted_tools = sorted(
            catalog.items(),
            key=lambda item: (
                1 if item[1].get("master_geometry") else 0,
                1 if "TOOL_SLOT" in item[0] else 0
            )
        )
        for uid, m in sorted_tools:
            if m.get("tray_id") == tray_id and m.get("slot_index") is not None:
                slot_assignment_map[m["slot_index"] + 1] = uid

        w_step = float(w_w) / float(slot_count)
        h_step = float(h_w) / float(slot_count)

        slot_regions = []
        for s_idx in range(slot_count):
            if custom_slots and s_idx < len(custom_slots):
                c_s = custom_slots[s_idx]
                slot_regions.append((int(c_s.get("x1", 0)), int(c_s.get("y1", 0)), int(c_s.get("x2", w_w)), int(c_s.get("y2", h_w))))
            elif resolved_orientation == "horizontal":
                slot_regions.append((0, int(s_idx * h_step), int(w_w), int((s_idx + 1) * h_step)))
            else:
                slot_regions.append((int(s_idx * w_step), 0, int((s_idx + 1) * w_step), int(h_w)))

        fod_items = self.scan_surface_fod(warped_bgr, slot_regions)

        # 5. Bước 3: Duyệt ma trận phân vị và áp dụng Bộ Lọc 3 Cổng Vàng
        slot_details: List[SlotInspectionResult] = []
        forensic_logs: List[ForensicLogRecord] = []
        first_error_code = ModbusErrorCode.NORMAL_OK
        first_error_msg = ""
        has_mechanical_hazard = bool(len(fod_items) > 0)
        detected_tool_skus_in_tray = set()

        for s_idx in range(slot_count):
            rx1, ry1, rx2, ry2 = slot_regions[s_idx]
            slot_area = float(max(1, (rx2 - rx1) * (ry2 - ry1)))

            sub_neon = neon_mask[ry1:ry2, rx1:rx2]
            sub_tool = tool_mask[ry1:ry2, rx1:rx2]
            n_neon = int(np.count_nonzero(sub_neon))
            n_tool = int(np.count_nonzero(sub_tool))
            neon_ratio = float(n_neon) / slot_area
            tool_ratio = float(n_tool) / slot_area

            expected_sku = slot_assignment_map.get(s_idx + 1) or f"{tray_id}_SLOT_{s_idx+1:02d}"

            slot_w, slot_h = rx2 - rx1, ry2 - ry1
            is_horiz_slot = (resolved_orientation == "horizontal") or (custom_slots and slot_w > slot_h)
            if is_horiz_slot:
                tail_sub = sub_neon[:, int(slot_w * 0.65):]
            else:
                tail_sub = sub_neon[int(slot_h * 0.65):, :]
            tail_exposed_ratio = round(float(np.count_nonzero(tail_sub)) / float(max(1, tail_sub.size)), 4)

            # Khử đứt khúc kim loại do bóng đổ / specular highlight bằng Morphological Close theo trục
            k_size = (15, 5) if is_horiz_slot else (5, 15)
            kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, k_size)
            sub_tool_closed = cv2.morphologyEx(sub_tool, cv2.MORPH_CLOSE, kernel_close)

            min_tool_cnt_area = max(400.0, slot_area * 0.015)
            cnts, _ = cv2.findContours(sub_tool_closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            large_cnts = [c for c in cnts if cv2.contourArea(c) > min_tool_cnt_area]

            tool_length_px = 0.0
            tool_width_px = 0.0
            aspect_ratio = 0.0
            dev_deg = 0.0
            if large_cnts:
                c_max = max(large_cnts, key=cv2.contourArea)
                rect = cv2.minAreaRect(c_max)
                w_box, h_box = rect[1]
                tool_length_px = round(float(max(w_box, h_box)), 1)
                tool_width_px = round(float(min(w_box, h_box)), 1)
                aspect_ratio = round(float(tool_length_px / max(1.0, tool_width_px)), 2)
                norm = abs(rect[2])
                while norm > 90.0:
                    norm -= 90.0
                dev_deg = round(float(min(abs(norm - 0.0), abs(norm - 90.0))), 1)

            # Phân tích so khớp Viền Hốc Chuẩn (Pocket Contour) vs Viền Vật Thể (Tool Contour)
            pocket_poly_pts = []
            if custom_slots and s_idx < len(custom_slots) and "polygon" in custom_slots[s_idx] and len(custom_slots[s_idx]["polygon"]) >= 3:
                pocket_poly_pts = custom_slots[s_idx]["polygon"]
            else:
                # Tính vùng lòng rãnh xốp chuẩn của hốc theo biên dạng thực tế khay
                if is_horiz_slot:
                    px1 = max(30, int(slot_w * 0.06))
                    px2 = min(slot_w - 20, int(slot_w * 0.94))
                    py1 = ry1 + 6
                    py2 = ry2 - 6
                else:
                    px1 = rx1 + 6
                    px2 = rx2 - 6
                    py1 = max(30, int(slot_h * 0.06))
                    py2 = min(slot_h - 20, int(slot_h * 0.94))
                pocket_poly_pts = [[px1, py1], [px2, py1], [px2, py2], [px1, py2]]

            tool_contour_pts = []
            spillover_ratio = 0.0
            max_spillover_px = 0.0
            containment_ratio = 1.0

            if large_cnts:
                c_max = max(large_cnts, key=cv2.contourArea)
                # Chuyển contour sang tọa độ toàn khay (800x400)
                c_shifted = c_max.copy()
                c_shifted[:, :, 0] += rx1
                c_shifted[:, :, 1] += ry1
                tool_contour_pts = c_shifted.reshape(-1, 2).tolist()

                # Đo đạc tràn bờ (Spillage) so với viền hốc chuẩn
                pocket_np = np.array(pocket_poly_pts, dtype=np.int32)
                spill_count = 0
                max_d = 0.0
                pts_sample = tool_contour_pts[::max(1, len(tool_contour_pts) // 80)]
                for pt in pts_sample:
                    dist = cv2.pointPolygonTest(pocket_np, (float(pt[0]), float(pt[1])), True)
                    if dist < -8.0:  # Tràn ra ngoài bờ xốp quá dung sai 8px (~2.5mm)
                        spill_count += 1
                        if abs(dist) > max_d:
                            max_d = abs(dist)

                spillover_ratio = round(float(spill_count) / float(max(1, len(pts_sample))), 4)
                containment_ratio = round(1.0 - spillover_ratio, 4)
                max_spillover_px = round(float(max_d), 1)

            # Đấu nối Bộ So Khớp Dung Sai Mẫu Vàng +/- 2mm (TolerantContourComparator)
            in_band_ratio = 1.0
            band_match_score = 1.0
            feedback_tier = FeedbackTier.GREEN_PASS.value

            if large_cnts and pocket_poly_pts:
                # Chuyển đa giác hốc chuẩn sang hệ tọa độ cục bộ hốc (0..w_crop, 0..h_crop)
                local_pocket_pts = [[int(pt[0] - rx1), int(pt[1] - ry1)] for pt in pocket_poly_pts]
                p_np = np.array(local_pocket_pts, dtype=np.int32)
                p_bx, p_by, p_bw, p_bh = cv2.boundingRect(p_np)
                p_area = float(cv2.contourArea(p_np))
                p_ar = float(max(p_bw, p_bh) / max(1.0, min(p_bw, p_bh)))

                slot_baseline = GoldenBaselineProfile(
                    slot_id=f"{tray_id}_slot_{s_idx+1}",
                    tool_sku=expected_sku,
                    tool_name=expected_sku,
                    nominal_area_px=max(100.0, p_area),
                    aspect_ratio=round(p_ar, 3),
                    bbox=(p_bx, p_by, p_bw, p_bh),
                    tolerance_px=5,  # Hành lang dung sai +/- 2mm (~5px)
                    contour_points=local_pocket_pts
                )

                slot_crop_ret = warped_bgr[ry1:ry2, rx1:rx2]
                comp_res = self.contour_comparator.compare(
                    baseline=slot_baseline,
                    return_crop_bgr=slot_crop_ret,
                    return_mask=sub_tool_closed
                )
                in_band_ratio = comp_res.in_band_ratio
                band_match_score = comp_res.match_score
                feedback_tier = comp_res.feedback_tier.value

            # CỔNG 1: Đánh giá Hốc Trống
            has_tool = (len(large_cnts) > 0) or (tool_ratio >= 0.16)
            if tail_exposed_ratio >= 0.85 or (neon_ratio >= 0.55 and len(large_cnts) == 0):
                is_empty = True
            elif not has_tool:
                slot_analysis = self.segmenter.analyze_slot(
                    rectified_bgr=warped_bgr,
                    x_start=rx1, x_end=rx2, y_start=ry1, y_end=ry2,
                    cavity_mask=neon_mask, tool_mask=tool_mask,
                    orientation="horizontal" if is_horiz_slot else "vertical"
                )
                is_empty = slot_analysis["is_empty"] or is_entire_tray_empty
            else:
                is_empty = False

            slot_crop = warped_bgr[ry1:ry2, rx1:rx2]
            is_contour_tilted = (tool_length_px > 100.0 and dev_deg > 25.0 and tool_width_px < 65.0) or (spillover_ratio > 0.15 and max_spillover_px > 15.0)
            color_metric = ColorDensityMetrics(
                exposed_ratio=neon_ratio,
                is_empty=is_empty,
                is_tilted=is_contour_tilted,
                tail_exposed_ratio=tail_exposed_ratio,
                size_matched=(tail_exposed_ratio <= 0.20)
            )

            identity_metric = None
            if is_empty:
                state = SlotState.VACANT
                verdict = SystemVerdict.PASS
                msg = "Hốc trống hợp lệ (Dụng cụ đang mượn)"
                matched_sku = None
            else:
                # CỔNG 2: Đánh giá Hình Thái Học Xác Định (Geometric Ground Truth & Spillage)
                if is_contour_tilted:
                    state = SlotState.TILTED_MISALIGNED
                    verdict = SystemVerdict.FAIL
                    msg = f"Dụng cụ bị kênh xốp / đặt lệch (Góc {dev_deg}°, Tràn bờ {spillover_ratio*100:.0f}%, Nhô lệch {max_spillover_px}px)"
                    has_mechanical_hazard = True
                    if first_error_code == ModbusErrorCode.NORMAL_OK:
                        first_error_code = ModbusErrorCode.TILTED_MISALIGNED
                        first_error_msg = msg
                elif tail_exposed_ratio > 0.20:
                    state = SlotState.WRONG_SLOT_SIZE
                    verdict = SystemVerdict.FAIL
                    msg = f"Cắm nhầm cỡ dao: hở {tail_exposed_ratio*100:.1f}% đuôi rãnh"
                    if first_error_code == ModbusErrorCode.NORMAL_OK:
                        first_error_code = ModbusErrorCode.WRONG_SLOT_SIZE
                        first_error_msg = msg
                elif tool_length_px > 0 and tool_length_px < (h_w * 0.10):
                    state = SlotState.WRONG_SLOT_SIZE
                    verdict = SystemVerdict.FAIL
                    msg = f"Chiều dài quá ngắn ({tool_length_px}px), không đúng cỡ hốc"
                    if first_error_code == ModbusErrorCode.NORMAL_OK:
                        first_error_code = ModbusErrorCode.WRONG_SLOT_SIZE
                        first_error_msg = msg
                else:
                    # CỔNG 3: Thẩm Định Định Danh & Đặc Trưng Trắc Điểm
                    identity_metric = self.extractor.identify_tool(
                        tool_crop_bgr=slot_crop,
                        registered_catalogs=catalog,
                        allowed_tray_skus=allowed_skus,
                        tool_mask=sub_tool
                    )
                    matched_sku = identity_metric.matched_sku
                    sim_score = identity_metric.similarity_score

                    if not identity_metric.is_registered or sim_score < 0.40:
                        state = SlotState.UNKNOWN_OBJECT
                        verdict = SystemVerdict.FAIL
                        msg = f"Phát hiện vật lạ chưa đăng ký (Sim: {sim_score:.2f})"
                        if first_error_code == ModbusErrorCode.NORMAL_OK:
                            first_error_code = ModbusErrorCode.UNKNOWN_OBJECT
                            first_error_msg = msg
                    elif not identity_metric.belongs_to_this_tray:
                        state = SlotState.WRONG_TRAY
                        verdict = SystemVerdict.FAIL
                        msg = f"Dụng cụ {matched_sku} thuộc khay khác, đặt nhầm khay"
                        if first_error_code == ModbusErrorCode.NORMAL_OK:
                            first_error_code = ModbusErrorCode.WRONG_TRAY
                            first_error_msg = msg
                    elif expected_sku and (s_idx + 1 in slot_assignment_map) and matched_sku != expected_sku and (tail_exposed_ratio > 0.18):
                        state = SlotState.WRONG_SLOT_SIZE
                        verdict = SystemVerdict.FAIL
                        msg = f"Cắm nhầm hốc: Hốc #{s_idx+1} quy định '{expected_sku}', phát hiện '{matched_sku}'"
                        if first_error_code == ModbusErrorCode.NORMAL_OK:
                            first_error_code = ModbusErrorCode.WRONG_SLOT_SIZE
                            first_error_msg = msg
                    else:
                        state = SlotState.OCCUPIED
                        verdict = SystemVerdict.PASS
                        msg = "Đúng vị trí, đúng kích thước, đúng chủng loại"

            slot_res = SlotInspectionResult(
                slot_index=s_idx + 1,
                expected_sku=expected_sku,
                state=state,
                color_metrics=color_metric,
                identity_metrics=identity_metric,
                slot_verdict=verdict,
                error_message=msg if verdict == SystemVerdict.FAIL else "",
                containment_ratio=containment_ratio,
                spillover_ratio=spillover_ratio,
                max_spillover_px=max_spillover_px,
                tilt_angle_deg=dev_deg,
                in_band_ratio=in_band_ratio,
                band_match_score=band_match_score,
                feedback_tier=feedback_tier,
                pocket_contour=pocket_poly_pts,
                tool_contour=tool_contour_pts
            )
            slot_details.append(slot_res)

            if verdict == SystemVerdict.FAIL:
                ticket_id = f"TICKET_{int(time.time())}_{s_idx+1}"
                crop_fn = f"evidence_{tray_id}_s{s_idx+1}_{int(time.time())}.jpg"
                crop_path = os.path.join(self.evidence_dir, crop_fn)
                rel_crop_url = ""
                try:
                    if self.persist_legacy_evidence and cv2.imwrite(crop_path, slot_crop):
                        rel_crop_url = f"/data/evidence/{crop_fn}"
                except Exception:
                    rel_crop_url = ""

                sev = ViolationSeverity.CRITICAL_COLLISION_HAZARD if state == SlotState.TILTED_MISALIGNED else ViolationSeverity.WARNING_TRACE_ONLY
                rec = ForensicLogRecord(
                    ticket_id=ticket_id,
                    user_id=request.operator.user_id,
                    user_name=request.operator.user_name,
                    tray_id=tray_id,
                    slot_index=s_idx + 1,
                    violation_code=int(first_error_code),
                    violation_name=state.value,
                    severity=sev,
                    description=msg,
                    tail_exposed_ratio=tail_exposed_ratio,
                    measured_length_px=tool_length_px,
                    geometric_similarity=identity_metric.geometric_similarity if identity_metric else 0.0,
                    ai_similarity=identity_metric.ai_similarity if identity_metric else 0.0,
                    tilt_angle_deg=dev_deg,
                    after_photo_url=rel_crop_url
                )
                forensic_logs.append(rec)

                try:
                    if self.persist_legacy_evidence:
                        self.db.record_violation(
                            tool_uid=matched_sku or expected_sku,
                            user_id=request.operator.user_id,
                            user_name=request.operator.user_name,
                            action="VIOLATION",
                            frame_id=frame_id,
                            tray_id=tray_id,
                            slot_index=s_idx,
                            reason=msg,
                            after_photo_url=rel_crop_url
                        )
                except Exception:
                    pass

        detected_occupied = sum(1 for s in slot_details if s.state == SlotState.OCCUPIED)
        detected_vacant = sum(1 for s in slot_details if s.state == SlotState.VACANT)
        invalid_count = sum(1 for s in slot_details if s.slot_verdict == SystemVerdict.FAIL)

        crit_1 = all(s.state not in [SlotState.TILTED_MISALIGNED, SlotState.WRONG_SLOT_SIZE] for s in slot_details)
        crit_2 = (detected_occupied + detected_vacant == slot_count)
        crit_3 = all(s.state not in [SlotState.UNKNOWN_OBJECT, SlotState.WRONG_TRAY] for s in slot_details)
        overall_pass = (crit_1 and crit_2 and crit_3 and invalid_count == 0 and not has_mechanical_hazard)
        final_verdict = SystemVerdict.PASS if overall_pass else SystemVerdict.FAIL

        # 7. Phân cấp an toàn cơ điện (NGUYÊN TẮC: KHÔNG KHÓA CỬA VITME CHO LỖI QUẢN LÝ)
        if overall_pass:
            violation_sev = ViolationSeverity.NORMAL
            door_allowed = True
            carousel_allowed = True
            modbus_err = int(ModbusErrorCode.NORMAL_OK)
            status_msg = "Kiểm toán 100% ĐẠT CHUẨN: Đủ số lượng, đúng chủng loại, đúng vị trí."
        elif has_mechanical_hazard:
            violation_sev = ViolationSeverity.CRITICAL_COLLISION_HAZARD
            door_allowed = True  # Cửa vẫn cho đóng bình thường để bảo vệ buồng tủ
            carousel_allowed = False  # KHÓA LỆNH QUAY TRỤC CHÍNH TỦ XOAY ĐỂ CHỐNG VA CHẠM
            modbus_err = int(first_error_code) if first_error_code != ModbusErrorCode.NORMAL_OK else 104
            status_msg = f"CẢNH BÁO NGUY HIỂM CƠ KHÍ: Khóa lệnh quay tủ xoay do: {first_error_msg or 'Kênh xốp / Dị vật'}"
        else:
            violation_sev = ViolationSeverity.WARNING_TRACE_ONLY
            door_allowed = True  # CỬA VITME LUÔN MỞ LỆNH ĐÓNG BÌNH THƯỜNG ĐỂ TRUY VẾT
            carousel_allowed = True
            modbus_err = int(first_error_code)
            status_msg = f"GHI NHẬN HỘP ĐEN PHÁP CHỨNG: Cửa đóng bình thường, ghi nhận {invalid_count} hốc sai lệch vào sổ cái."

        elapsed_ms = round((time.perf_counter() - start_t) * 1000.0, 2)

        return TrayAuditResult(
            tray_id=tray_id,
            frame_id=frame_id,
            verdict=final_verdict,
            criterion_1_position_ok=crit_1,
            criterion_2_quantity_ok=crit_2,
            criterion_3_identity_ok=crit_3,
            nominal_capacity=slot_count,
            detected_occupied=detected_occupied,
            detected_vacant=detected_vacant,
            invalid_count=invalid_count,
            slots_detail=slot_details,
            modbus_close_door_allowed=door_allowed,
            carousel_rotation_allowed=carousel_allowed,
            violation_severity=violation_sev,
            modbus_error_code=modbus_err,
            forensic_logs=forensic_logs,
            status_message=status_msg,
            execution_time_ms=elapsed_ms
        )
