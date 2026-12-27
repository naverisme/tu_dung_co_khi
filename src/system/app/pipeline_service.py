"""Compatibility service for the legacy observatory and its isolated tests.

Profile inspection uses DịchVụThịGiác instead. This adapter retains explicit
simulation and inventory behavior; it is not the production profile core.
"""

from typing import Dict, List, Optional, Any
import os
import json
import base64
import time
import cv2
import numpy as np

from src.core.types import (
    SlotState,
    SystemVerdict,
    ModbusErrorCode,
    TrayAuditResult,
)
from src.ai_vision.locator.frame_tray_locator import FrameTrayLocator
from src.ai_vision.inspection.color_density_evaluator import ColorDensityEvaluator
from src.ai_vision.inspection.tool_feature_extractor import ToolFeatureExtractor
from src.ai_vision.inspection.adaptive_segmenter import AdaptiveSegmenter
from src.system.database.custody_manager import CustodyManager
from src.system.hardware.modbus_controller import ModbusController


class PipelineService:
    """Dịch vụ thực thi từng bước quy trình thị giác máy và lưu trữ dữ liệu thật."""

    def __init__(self, db_path: Optional[str] = None):
        self.locator = FrameTrayLocator(target_size=(800, 400))
        self.evaluator = ColorDensityEvaluator(neon_hsv_lower=(80, 100, 70), neon_hsv_upper=(130, 255, 255))
        self.adaptive_segmenter = AdaptiveSegmenter()
        self.extractor = ToolFeatureExtractor(use_gpu=False)
        self.db = CustodyManager(db_path=db_path)
        self.modbus = ModbusController(simulate=True)
        self.modbus.connect()

        # Nạp bảng hiệu chuẩn 4 điểm chuẩn từ config
        self.calibrations = {}
        calib_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "config", "tray_calibration.json"))
        if os.path.exists(calib_path):
            try:
                with open(calib_path, "r", encoding="utf-8") as f:
                    self.calibrations = json.load(f).get("calibrations", {})
            except Exception:
                pass

        # Thư mục lưu trữ ảnh bằng chứng upload
        self.evidence_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "evidence"))
        os.makedirs(self.evidence_dir, exist_ok=True)

    def resolve_corners(
        self,
        sample_path: Optional[str] = None,
        tray_id: Optional[str] = None,
        custom_corners: Optional[List[List[int]]] = None
    ) -> List[List[int]]:
        """
        Xác định tọa độ 4 điểm góc nắn phẳng phối cảnh:
        1. Ưu tiên custom_corners hợp lệ được cung cấp rõ ràng.
        2. Tra cứu trực tiếp từ CSDL bảng trays (corners_json) theo tray_id.
        3. Tra cứu từ khung cha (frames.relative_tray_layout) theo tray_id.
        4. Tra cứu từ bộ nhớ/cấu hình self.calibrations theo tray_id.
        5. Tra cứu theo tên file ảnh sample_path trong self.calibrations.
        6. Không có hiệu chuẩn thì báo lỗi; không dùng góc cố định mặc định.
        """
        if custom_corners and len(custom_corners) == 4:
            return custom_corners

        # 2 & 3. Tra cứu CSDL SQLite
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

        # 4. Tra cứu self.calibrations theo tray_id
        if tray_id and tray_id in self.calibrations:
            pts = self.calibrations[tray_id]
            if isinstance(pts, list) and len(pts) == 4:
                return pts

        # 5. Tra cứu theo tên file
        if sample_path:
            clean_fn = os.path.basename(sample_path)
            sorted_calibs = sorted(self.calibrations.items(), key=lambda x: len(x[0]), reverse=True)
            for k, pts in sorted_calibs:
                if k != "default" and k in clean_fn:
                    if isinstance(pts, list) and len(pts) == 4:
                        return pts

        raise ValueError("Không có hiệu chuẩn khay hợp lệ; cần profile hoặc góc đã xác định, không dùng tọa độ mặc định.")

    @staticmethod
    def encode_image_base64(img_bgr: np.ndarray, format_ext: str = ".jpg") -> str:
        """Mã hóa ảnh OpenCV sang Base64 Data URL để gửi lên Web UI."""
        if img_bgr is None or img_bgr.size == 0:
            return ""
        success, buffer = cv2.imencode(format_ext, img_bgr)
        if not success:
            return ""
        b64_str = base64.b64encode(buffer).decode("utf-8")
        mime = "image/png" if format_ext == ".png" else "image/jpeg"
        return f"data:{mime};base64,{b64_str}"

    @staticmethod
    def decode_base64_image(base64_str: str) -> Optional[np.ndarray]:
        """Giải mã chuỗi Base64 Data URL từ client thành ảnh OpenCV BGR."""
        try:
            if "," in base64_str:
                base64_str = base64_str.split(",")[1]
            img_bytes = base64.b64decode(base64_str)
            nparr = np.frombuffer(img_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            return img
        except Exception:
            return None

    def preview_calibration_warp(
        self,
        img_bgr: np.ndarray,
        corners: List[List[int]]
    ) -> Dict[str, Any]:
        """Bước 1.2: Xem trước kết quả nắn phẳng 2D Top-Down từ 4 điểm góc chọn trên ảnh."""
        if len(corners) != 4:
            raise ValueError("Cần đúng 4 điểm góc [TL, TR, BR, BL]!")

        # Vẽ 4 điểm góc và viền tứ giác lên ảnh gốc
        annotated_raw = img_bgr.copy()
        pts = np.array(corners, dtype=np.int32)
        cv2.polylines(annotated_raw, [pts], isClosed=True, color=(0, 255, 255), thickness=3)

        corner_labels = ["1. Top-Left", "2. Top-Right", "3. Bottom-Right", "4. Bottom-Left"]
        corner_colors = [(0, 255, 0), (0, 200, 255), (0, 0, 255), (255, 100, 0)]
        for i, (pt, label, col) in enumerate(zip(corners, corner_labels, corner_colors)):
            cv2.circle(annotated_raw, (int(pt[0]), int(pt[1])), 8, col, -1)
            cv2.circle(annotated_raw, (int(pt[0]), int(pt[1])), 12, (255, 255, 255), 2)
            cv2.putText(annotated_raw, label, (int(pt[0]) + 15, int(pt[1]) + 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)

        # Nắn phẳng 2D
        warped_bgr, _, _ = self.locator.warp_perspective(img_bgr, corners)

        return {
            "annotated_raw_image": self.encode_image_base64(annotated_raw),
            "rectified_image": self.encode_image_base64(warped_bgr),
            "warp_width": 800,
            "warp_height": 400,
            "corners": corners
        }

    def auto_detect_pockets(
        self,
        warped_bgr: np.ndarray,
        min_area: int = 800
    ) -> List[Dict[str, Any]]:
        """
        Tự động nhận diện các hốc rãnh bất kỳ (hình học tự do) từ ảnh khay nắn phẳng 2D.
        1. Quét mặt nạ màu Neon bọt xốp khay rỗng (5S high contrast).
        2. Nếu khay chứa sẵn dụng cụ, bóc tách vùng vật liệu kim loại / cán dao cụ.
        3. Khử nhiễu biên và hợp nhất các vùng đệm ngón tay bằng biến đổi hình thái học.
        4. Trích xuất bounding box [x1, y1, x2, y2], tâm điểm và đa giác bao hốc.
        """
        h_w, w_w = warped_bgr.shape[:2]
        neon_mask = self.evaluator.extract_tray_color_mask(warped_bgr)
        tray_inner_mask = np.zeros((h_w, w_w), dtype=np.uint8)
        tray_inner_mask[10:h_w-10, 10:w_w-10] = 255

        neon_px = int(np.count_nonzero(neon_mask))

        if neon_px > 3000:
            target_mask = cv2.bitwise_and(neon_mask, tray_inner_mask)
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
            target_mask = cv2.morphologyEx(target_mask, cv2.MORPH_CLOSE, kernel)
        else:
            tool_mask = self.evaluator.extract_tool_material_mask(warped_bgr, neon_mask)
            target_mask = cv2.bitwise_and(tool_mask, tray_inner_mask)
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11))
            target_mask = cv2.morphologyEx(target_mask, cv2.MORPH_CLOSE, kernel)

        cnts, _ = cv2.findContours(target_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        detected = []
        for c in cnts:
            area = float(cv2.contourArea(c))
            if area < min_area:
                continue
            x, y, w, h = cv2.boundingRect(c)
            # Loại trừ nếu bao phủ quá 95% khay
            if w > w_w * 0.95 and h > h_w * 0.95:
                continue

            pad = 6
            x1 = max(0, x - pad)
            y1 = max(0, y - pad)
            x2 = min(w_w, x + w + pad)
            y2 = min(h_w, y + h + pad)

            eps = 0.015 * cv2.arcLength(c, True)
            approx = cv2.approxPolyDP(c, eps, True)
            poly_pts = approx.reshape(-1, 2).tolist()

            detected.append({
                "x1": int(x1),
                "y1": int(y1),
                "x2": int(x2),
                "y2": int(y2),
                "width": int(x2 - x1),
                "height": int(y2 - y1),
                "area": int(area),
                "centroid": [int(x + w / 2), int(y + h / 2)],
                "polygon": poly_pts
            })

        if detected:
            avg_w = float(np.mean([p["width"] for p in detected]))
            avg_h = float(np.mean([p["height"] for p in detected]))
            if avg_h > avg_w * 1.3:
                detected.sort(key=lambda p: p["x1"])
            elif avg_w > avg_h * 1.3:
                detected.sort(key=lambda p: p["y1"])
            else:
                detected.sort(key=lambda p: ((p["y1"] // 60) * 1000 + p["x1"]))

        for idx, item in enumerate(detected):
            item["slot_index"] = idx

        return detected

    def register_tool_with_ai_vector(
        self,
        tool_img_bgr: np.ndarray,
        tool_uid: str,
        model_name: str,
        frame_id: str,
        tray_id: str,
        slot_index: int,
        nominal_size_mm: float
    ) -> Dict[str, Any]:
        """Bước 1.3: Trích xuất vector đặc trưng AI 576-D và đăng ký dụng cụ vào CSDL SQLite."""
        if tool_img_bgr is None or tool_img_bgr.size == 0:
            raise ValueError("Ảnh dụng cụ mẫu không hợp lệ!")

        # Trích xuất vector thật từ MobileNetV3
        feat_vector = self.extractor.extract_embedding(tool_img_bgr)
        vec_list = feat_vector.tolist()
        norm_val = float(np.linalg.norm(feat_vector))

        # Lưu vào SQLite WAL
        self.db.register_tool_instance(
            tool_uid=tool_uid,
            model_name=model_name,
            frame_id=frame_id,
            tray_id=tray_id,
            slot_index=slot_index,
            nominal_size_mm=nominal_size_mm,
            master_embedding=vec_list
        )

        return {
            "tool_uid": tool_uid,
            "model_name": model_name,
            "frame_id": frame_id,
            "tray_id": tray_id,
            "slot_index": slot_index,
            "nominal_size_mm": nominal_size_mm,
            "embedding_dimension": len(vec_list),
            "l2_norm": round(norm_val, 4),
            "sample_vector_preview": [round(x, 4) for x in vec_list[:16]],
            "tool_thumbnail": self.encode_image_base64(tool_img_bgr)
        }

    def register_slot_master(
        self,
        raw_tray_img_bgr: np.ndarray,
        tray_id: str,
        slot_index: int, # 1-based index
        tool_uid: str,
        model_name: str,
        nominal_size_mm: float = 0.0,
        corners: Optional[List[List[int]]] = None,
        orientation: Optional[str] = "vertical",
        custom_bbox: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """Đăng ký Master Vector trực tiếp từ hốc khay thực tế (In-Situ Tool Registration)."""
        applied_corners = self.resolve_corners(tray_id=tray_id, custom_corners=corners)
        warped_bgr, _, _ = self.locator.warp_perspective(raw_tray_img_bgr, applied_corners)
        h_w, w_w = warped_bgr.shape[:2]

        tray_meta = self.db.get_tray(tray_id)
        slot_count = tray_meta.get("slot_count", 6) if tray_meta else 6
        frame_id = tray_meta.get("frame_id", "FR_01") if tray_meta else "FR_01"

        resolved_orientation = (orientation or (tray_meta.get("orientation") if tray_meta else None) or "vertical").lower()

        custom_slots = []
        if tray_meta and tray_meta.get("custom_slots_json"):
            try:
                custom_slots = json.loads(tray_meta["custom_slots_json"])
            except Exception:
                custom_slots = []

        if custom_slots:
            slot_count = max(slot_count, len(custom_slots))

        w_step = float(w_w) / float(slot_count)
        h_step = float(h_w) / float(slot_count)

        # Chuẩn hóa chỉ số hốc rãnh: chấp nhận cả 0-indexed (0..N-1) lẫn 1-indexed (1..N)
        if 0 <= slot_index < slot_count:
            s_idx = slot_index
        else:
            s_idx = max(0, min(slot_count - 1, slot_index - 1))

        if custom_bbox and len(custom_bbox) == 4:
            rx1, ry1, rx2, ry2 = [int(v) for v in custom_bbox]
        elif custom_slots and s_idx < len(custom_slots):
            c_slot = custom_slots[s_idx]
            rx1 = int(c_slot.get("x1", 0))
            ry1 = int(c_slot.get("y1", 0))
            rx2 = int(c_slot.get("x2", w_w))
            ry2 = int(c_slot.get("y2", h_w))
        elif resolved_orientation == "horizontal":
            ry1 = int(s_idx * h_step)
            ry2 = int((s_idx + 1) * h_step)
            rx1 = 0
            rx2 = int(w_w)
        else:
            rx1 = int(s_idx * w_step)
            rx2 = int((s_idx + 1) * w_step)
            ry1 = 0
            ry2 = int(h_w)

        slot_crop = warped_bgr[ry1:ry2, rx1:rx2]
        neon_mask = self.evaluator.extract_tray_color_mask(warped_bgr)
        tool_mask = self.evaluator.extract_tool_material_mask(warped_bgr, neon_mask)
        tool_mask[:35, :] = 0; tool_mask[370:, :] = 0
        sub_tool = tool_mask[ry1:ry2, rx1:rx2]

        # Trích xuất vector sạch cách ly phông xốp nền và đo đạc 16 chỉ số hình học xác định
        cand_geo, cand_clean_mask = self.extractor.geo_extractor.extract_metrics_from_crop(slot_crop, candidate_mask=sub_tool)
        geo_dict = self.extractor.geo_extractor.to_dict(cand_geo)
        applied_mask = cand_clean_mask if cand_clean_mask is not None else sub_tool

        feat_vector = self.extractor.extract_embedding(slot_crop, tool_mask=applied_mask)
        vec_list = feat_vector.tolist()

        self.db.register_tool_instance(
            tool_uid=tool_uid,
            model_name=model_name,
            frame_id=frame_id,
            tray_id=tray_id,
            slot_index=s_idx, # 0-based
            nominal_size_mm=nominal_size_mm,
            master_embedding=vec_list,
            master_geometry=geo_dict
        )

        return {
            "success": True,
            "tool_uid": tool_uid,
            "model_name": model_name,
            "frame_id": frame_id,
            "tray_id": tray_id,
            "slot_index": slot_index,
            "nominal_size_mm": nominal_size_mm,
            "embedding_dimension": len(vec_list),
            "geometric_ground_truth": geo_dict,
            "tool_thumbnail": self.encode_image_base64(slot_crop)
        }

    def register_all_slots_from_full_tray(
        self,
        raw_tray_img_bgr: np.ndarray,
        tray_id: str = "khay_co_le_8_19mm",
        corners: Optional[List[List[int]]] = None,
        orientation: Optional[str] = "vertical",
        slot_count: int = 6,
        custom_slots: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        Đăng ký hàng loạt Mẫu Chuẩn (Ground Truth) cho toàn bộ hốc rãnh từ ảnh chụp khay đầy đủ.
        Trích xuất đồng thời viền hình học (Contour/Hull/Hu Moments) và AI MobileNetV3 576-D.
        """
        applied_corners = self.resolve_corners(tray_id=tray_id, custom_corners=corners)
        warped_bgr, _, _ = self.locator.warp_perspective(raw_tray_img_bgr, applied_corners)
        h_w, w_w = warped_bgr.shape[:2]

        resolved_orientation = (orientation or "vertical").lower()
        active_custom_slots = custom_slots or []
        effective_count = len(active_custom_slots) if active_custom_slots else slot_count

        registered_slots = []
        w_step = float(w_w) / float(effective_count)
        h_step = float(h_w) / float(effective_count)

        for s_idx in range(effective_count):
            if active_custom_slots and s_idx < len(active_custom_slots):
                c_slot = active_custom_slots[s_idx]
                rx1 = int(c_slot.get("x1", 0))
                ry1 = int(c_slot.get("y1", 0))
                rx2 = int(c_slot.get("x2", w_w))
                ry2 = int(c_slot.get("y2", h_w))
                custom_bbox = [rx1, ry1, rx2, ry2]
            elif resolved_orientation == "horizontal":
                ry1 = int(s_idx * h_step)
                ry2 = int((s_idx + 1) * h_step)
                rx1 = 0
                rx2 = int(w_w)
                custom_bbox = None
            else:
                rx1 = int(s_idx * w_step)
                rx2 = int((s_idx + 1) * w_step)
                ry1 = 0
                ry2 = int(h_w)
                custom_bbox = None

            tool_uid = f"TOOL_SLOT_{s_idx + 1:02d}"
            model_name = f"Dụng Cụ Chuẩn Hốc #{s_idx + 1}"
            nominal_size_mm = float(8 + s_idx * 2)

            res = self.register_slot_master(
                raw_tray_img_bgr=raw_tray_img_bgr,
                tray_id=tray_id,
                slot_index=s_idx,
                tool_uid=tool_uid,
                model_name=model_name,
                nominal_size_mm=nominal_size_mm,
                corners=corners,
                orientation=resolved_orientation,
                custom_bbox=custom_bbox
            )
            slot_crop = warped_bgr[ry1:ry2, rx1:rx2]
            res["crop_base64"] = self.encode_image_base64(slot_crop)
            res["bbox"] = [rx1, ry1, rx2, ry2]
            registered_slots.append(res)

        return registered_slots

    def inspect_stage_step_by_step(
        self,
        img_bgr: np.ndarray,
        tray_id: str,
        corners: Optional[List[List[int]]] = None,
        slot_count: int = 6,
        assigned_slots: Optional[Dict[int, str]] = None,
        stage_name: str = "Lần 1",
        orientation: Optional[str] = "vertical",
        custom_slots: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Thực hiện toàn bộ quy trình thị giác máy từng bước (Step-by-Step Pipeline)
        và trả về đầy đủ ảnh phân tích lẫn số liệu trắc địa thật 100%.
        """
        start_t = time.perf_counter()

        # BƯỚC 0: Xác thực Danh tính & Vị trí Khay (Tray Localization & Verification)
        frame_id = "FR_01"
        tray_custom_slots = []
        try:
            tray_row = self.db.get_tray(tray_id)
            if tray_row:
                frame_id = tray_row.get("frame_id", frame_id)
                slot_count = tray_row.get("slot_count", slot_count)
                if tray_row.get("custom_slots_json"):
                    try:
                        tray_custom_slots = json.loads(tray_row["custom_slots_json"])
                    except Exception:
                        tray_custom_slots = []
        except Exception:
            pass

        active_custom_slots = custom_slots if (custom_slots is not None and len(custom_slots) > 0) else tray_custom_slots
        if active_custom_slots:
            slot_count = len(active_custom_slots)

        resolved_orientation = (orientation or (tray_row.get("orientation") if tray_row else None) or "vertical").lower()

        # Đảm bảo 4 điểm góc được tra cứu chính xác theo khay
        applied_corners = self.resolve_corners(
            tray_id=tray_id,
            custom_corners=corners
        )
        is_calibrated = bool(applied_corners)

        # 1. Ảnh Raw có vẽ 4 góc
        annotated_raw = img_bgr.copy()
        if applied_corners and len(applied_corners) == 4:
            pts = np.array(applied_corners, dtype=np.int32)
            cv2.polylines(annotated_raw, [pts], True, (0, 255, 255), 3)
            for idx, pt in enumerate(applied_corners):
                cv2.circle(annotated_raw, (int(pt[0]), int(pt[1])), 8, (0, 255, 0), -1)
                cv2.putText(annotated_raw, f"P{idx+1}", (int(pt[0]) + 10, int(pt[1]) - 5),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        # 2. Nắn phẳng phối cảnh 2D Top-Down (800x400)
        warped_bgr, _, _ = self.locator.warp_perspective(img_bgr, applied_corners)
        h_w, w_w = warped_bgr.shape[:2]

        # 3. Mặt nạ màu Neon khay xốp (HSV)
        neon_mask = self.evaluator.extract_tray_color_mask(warped_bgr)
        total_neon_px = int(np.count_nonzero(neon_mask))

        # 4. Mặt nạ vật liệu dụng cụ kim loại/nhựa
        tool_mask = self.evaluator.extract_tool_material_mask(warped_bgr, neon_mask)
        # Loại trừ viền kim loại buồng tủ sát 4 mép biên (trên/dưới/trái/phải)
        tool_mask[:35, :] = 0
        tool_mask[365:, :] = 0
        tool_mask[:, :25] = 0
        tool_mask[:, -25:] = 0
        total_tool_px = int(np.count_nonzero(tool_mask))

        # Phán đoán khay trống hoàn toàn nếu diện tích neon phủ >= 70% tổng diện tích khay (320,000 px)
        total_tray_area = float(h_w * w_w)
        is_entire_tray_empty = bool((float(total_neon_px) / total_tray_area) >= 0.70)

        # 5. Phân tích từng hốc rãnh theo diện tích chuẩn hóa tỷ lệ động (Scale-Invariant)
        catalog = self.db.get_registered_catalog()
        allowed_skus = [sku for sku, m in catalog.items() if m.get("tray_id") == tray_id]
        if not allowed_skus:
            allowed_skus = list(catalog.keys())

        # Xây dựng bảng tra cứu phân vị gán dao cụ chuẩn từ CSDL (Slot Assignment Map: 1-indexed)
        slot_assignment_map = {}
        for uid, m in catalog.items():
            if m.get("tray_id") == tray_id and m.get("slot_index") is not None:
                slot_assignment_map[m["slot_index"] + 1] = uid
        if assigned_slots:
            slot_assignment_map.update(assigned_slots)

        w_step = float(w_w) / float(slot_count)
        h_step = float(h_w) / float(slot_count)
        if resolved_orientation == "horizontal":
            slot_area = float(w_w) * h_step
        else:
            slot_area = w_step * float(h_w)
        min_tool_cnt_area = max(1800.0, slot_area * 0.035)

        annotated_rectified = warped_bgr.copy()
        slot_details = []
        first_error_code = ModbusErrorCode.NORMAL_OK
        first_error_message = ""
        detected_tool_skus_in_tray = set()

        for s_idx in range(slot_count):
            if active_custom_slots and s_idx < len(active_custom_slots):
                c_slot = active_custom_slots[s_idx]
                rx1 = int(c_slot.get("x1", 0))
                ry1 = int(c_slot.get("y1", 0))
                rx2 = int(c_slot.get("x2", w_w))
                ry2 = int(c_slot.get("y2", h_w))
                slot_area = float(max(1, (rx2 - rx1) * (ry2 - ry1)))
                min_tool_cnt_area = max(1000.0, slot_area * 0.035)
                cv2.rectangle(annotated_rectified, (rx1, ry1), (rx2, ry2), (255, 255, 0), 2)
                cv2.putText(annotated_rectified, f"#{s_idx+1}", (rx1 + 4, ry1 + 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2, cv2.LINE_AA)
            elif resolved_orientation == "horizontal":
                ry1 = int(s_idx * h_step)
                ry2 = int((s_idx + 1) * h_step)
                rx1 = 0
                rx2 = int(w_w)
                slot_area = float(w_w) * h_step
                min_tool_cnt_area = max(1800.0, slot_area * 0.035)
                cv2.line(annotated_rectified, (0, ry1), (int(w_w), ry1), (255, 255, 0), 1)
            else:
                rx1 = int(s_idx * w_step)
                rx2 = int((s_idx + 1) * w_step)
                ry1 = 0
                ry2 = int(h_w)
                slot_area = w_step * float(h_w)
                min_tool_cnt_area = max(1800.0, slot_area * 0.035)
                cv2.line(annotated_rectified, (rx1, 0), (rx1, int(h_w)), (255, 255, 0), 1)

            # Cắt ảnh con
            sub_neon = neon_mask[ry1:ry2, rx1:rx2]
            sub_tool = tool_mask[ry1:ry2, rx1:rx2]
            n_neon = int(np.count_nonzero(sub_neon))
            n_tool = int(np.count_nonzero(sub_tool))

            neon_ratio = float(n_neon) / float(slot_area)
            tool_ratio = float(n_tool) / float(slot_area)

            # Xác định dụng cụ được gán cho hốc rãnh
            expected_sku = slot_assignment_map.get(s_idx + 1) or f"{tray_id}_SLOT_{s_idx+1:02d}"

            # Tìm contour dụng cụ trong rãnh
            cnts, _ = cv2.findContours(sub_tool, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            large_cnts = [c for c in cnts if cv2.contourArea(c) > min_tool_cnt_area]
            has_tool = (len(large_cnts) > 0) or (tool_ratio >= 0.08)

            # Tỷ lệ màu đuôi rãnh (tự thích ứng Ngang / Dọc / Tự do)
            slot_w = rx2 - rx1
            slot_h = ry2 - ry1
            is_horiz_slot = (resolved_orientation == "horizontal") or (active_custom_slots and slot_w > slot_h)
            if is_horiz_slot:
                tail_x_start = int(slot_w * 0.65)
                tail_sub_neon = sub_neon[:, tail_x_start:]
            else:
                tail_y_start = int(slot_h * 0.65)
                tail_sub_neon = sub_neon[tail_y_start:, :]
            tail_tot_px = tail_sub_neon.size
            tail_exposed_ratio = round(float(np.count_nonzero(tail_sub_neon)) / float(max(1, tail_tot_px)), 4)

            # Phân tích hình học & góc nghiêng lệch (Geometric Ground Truth)
            tool_length_px = 0.0
            tool_width_px = 0.0
            aspect_ratio = 0.0
            metal_area_px = 0
            dev_deg = 0.0
            if large_cnts:
                c_max = max(large_cnts, key=cv2.contourArea)
                metal_area_px = int(cv2.contourArea(c_max))
                rect = cv2.minAreaRect(c_max)
                w_box, h_box = rect[1]
                tool_length_px = round(float(max(w_box, h_box)), 1)
                tool_width_px = round(float(min(w_box, h_box)), 1)
                aspect_ratio = round(float(tool_length_px / max(1.0, tool_width_px)), 2)
                _, _, angle = rect
                norm = abs(angle)
                while norm > 90.0:
                    norm -= 90.0
                dev_deg = round(float(min(abs(norm - 0.0), abs(norm - 90.0))), 1)

            # CỔNG 1: Đánh giá hốc trống tự thích nghi (Adaptive Cavity & Contrast Segmentation)
            slot_analysis = self.adaptive_segmenter.analyze_slot(
                rectified_bgr=warped_bgr,
                x_start=rx1,
                x_end=rx2,
                y_start=ry1,
                y_end=ry2,
                cavity_mask=neon_mask,
                tool_mask=tool_mask,
                orientation="horizontal" if is_horiz_slot else "vertical"
            )
            is_empty = slot_analysis["is_empty"]
            has_tool = slot_analysis["has_significant_tool"]
            if is_entire_tray_empty:
                is_empty = True

            slot_crop = warped_bgr[ry1:ry2, rx1:rx2]
            crop_b64 = self.encode_image_base64(slot_crop)
            geo_metrics_dict = {
                "length_px": tool_length_px,
                "width_px": tool_width_px,
                "aspect_ratio": aspect_ratio,
                "metal_area_px": metal_area_px
            }

            if is_empty:
                state = SlotState.VACANT
                verdict = SystemVerdict.PASS
                msg = "Hốc trống hợp lệ (Dụng cụ đang mượn)"
                matched_sku = None
                matched_name = "Trống"
                sim_score = 0.0
                geo_sim_val = 0.0
                ai_sim_val = 0.0
                box_color = (0, 200, 255) # Vàng cam
            else:
                # CỔNG 2: Nhận diện danh tính Hybrid (75% Chân lý hình học + 25% AI Vector)
                identity = self.extractor.identify_tool(
                    tool_crop_bgr=slot_crop,
                    registered_catalogs=catalog,
                    allowed_tray_skus=allowed_skus,
                    tool_mask=sub_tool
                )
                matched_sku = identity.matched_sku
                matched_name = identity.matched_name
                sim_score = identity.similarity_score
                geo_sim_val = identity.geometric_similarity
                ai_sim_val = identity.ai_similarity
                if identity.geometric_metrics:
                    geo_metrics_dict = self.extractor.geo_extractor.to_dict(identity.geometric_metrics)

                if not identity.is_registered or sim_score < 0.50:
                    state = SlotState.UNKNOWN_OBJECT
                    verdict = SystemVerdict.FAIL
                    if len(catalog) == 0:
                        msg = "Phát hiện vật thể trong hốc nhưng hệ thống chưa có mẫu chuẩn nào được lưu (CSDL rỗng)"
                    else:
                        msg = f"Phát hiện vật lạ chưa đăng ký trong CSDL (Sim: {sim_score:.2f})"
                    box_color = (0, 0, 255) # Đỏ
                    if first_error_code == ModbusErrorCode.NORMAL_OK:
                        first_error_code = ModbusErrorCode.UNKNOWN_OBJECT
                        first_error_message = msg
                elif not identity.belongs_to_this_tray:
                    state = SlotState.WRONG_TRAY
                    verdict = SystemVerdict.FAIL
                    msg = f"Dụng cụ {matched_sku} thuộc khay khác, đặt nhầm khay"
                    box_color = (0, 0, 255)
                    if first_error_code == ModbusErrorCode.NORMAL_OK:
                        first_error_code = ModbusErrorCode.WRONG_TRAY
                        first_error_message = msg
                elif expected_sku and (s_idx + 1 in slot_assignment_map) and matched_sku != expected_sku:
                    state = SlotState.WRONG_SLOT_SIZE
                    verdict = SystemVerdict.FAIL
                    msg = f"Đặt nhầm hốc: Hốc #{s_idx+1} quy định cho '{expected_sku}', nhưng phát hiện '{matched_sku}'"
                    box_color = (0, 0, 255)
                    if first_error_code == ModbusErrorCode.NORMAL_OK:
                        first_error_code = ModbusErrorCode.WRONG_SLOT_SIZE
                        first_error_message = msg
                elif not (s_idx + 1 in slot_assignment_map) and len(catalog) > 0:
                    state = SlotState.WRONG_SLOT_SIZE
                    verdict = SystemVerdict.FAIL
                    msg = f"Hốc #{s_idx+1} chưa được quy hoạch gán dao cụ trong CSDL nhưng phát hiện '{matched_name}'"
                    box_color = (0, 0, 255)
                    if first_error_code == ModbusErrorCode.NORMAL_OK:
                        first_error_code = ModbusErrorCode.WRONG_SLOT_SIZE
                        first_error_message = msg
                elif matched_sku in detected_tool_skus_in_tray:
                    state = SlotState.UNKNOWN_OBJECT
                    verdict = SystemVerdict.FAIL
                    msg = f"Cảnh báo trùng lặp: Dao cụ '{matched_sku}' xuất hiện ở nhiều hơn một hốc rãnh!"
                    box_color = (0, 0, 255)
                    if first_error_code == ModbusErrorCode.NORMAL_OK:
                        first_error_code = ModbusErrorCode.UNKNOWN_OBJECT
                        first_error_message = msg
                else:
                    if matched_sku:
                        detected_tool_skus_in_tray.add(matched_sku)
                    # CỔNG 3: Đánh giá vị trí & kích thước (Hình học thực tế)
                    if dev_deg > 25.0:
                        state = SlotState.TILTED_MISALIGNED
                        verdict = SystemVerdict.FAIL
                        msg = f"Dụng cụ bị kênh xốp / đặt lệch góc {dev_deg}°"
                        box_color = (0, 0, 255)
                        if first_error_code == ModbusErrorCode.NORMAL_OK:
                            first_error_code = ModbusErrorCode.TILTED_MISALIGNED
                            first_error_message = msg
                    elif tail_exposed_ratio > 0.20:
                        state = SlotState.WRONG_SLOT_SIZE
                        verdict = SystemVerdict.FAIL
                        msg = f"Cắm nhầm cỡ dao cụ: hở {tail_exposed_ratio*100:.1f}% đuôi rãnh"
                        box_color = (0, 0, 255)
                        if first_error_code == ModbusErrorCode.NORMAL_OK:
                            first_error_code = ModbusErrorCode.WRONG_SLOT_SIZE
                            first_error_message = msg
                    elif tool_length_px > 0 and tool_length_px < (h_w * 0.20):
                        state = SlotState.WRONG_SLOT_SIZE
                        verdict = SystemVerdict.FAIL
                        msg = f"Kích thước quá ngắn ({tool_length_px}px), không đúng cỡ hốc"
                        box_color = (0, 0, 255)
                        if first_error_code == ModbusErrorCode.NORMAL_OK:
                            first_error_code = ModbusErrorCode.WRONG_SLOT_SIZE
                            first_error_message = msg
                    else:
                        state = SlotState.OCCUPIED
                        verdict = SystemVerdict.PASS
                        msg = "Đúng vị trí, đúng kích thước, đúng chủng loại"
                        box_color = (0, 255, 0) # Xanh lá

            # Vẽ nhãn trạng thái lên ảnh phẳng
            cv2.rectangle(annotated_rectified, (rx1 + 3, 5), (rx2 - 3, h_w - 5), box_color, 2)
            cv2.putText(annotated_rectified, f"#{s_idx+1} {state.value}", (rx1 + 6, 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, box_color, 2)

            slot_details.append({
                "slot_index": s_idx + 1,
                "expected_sku": expected_sku,
                "matched_sku": matched_sku,
                "matched_name": matched_name,
                "similarity_score": sim_score,
                "geometric_similarity": geo_sim_val,
                "ai_similarity": ai_sim_val,
                "exposed_neon_px": n_neon,
                "tail_exposed_ratio": tail_exposed_ratio,
                "tilt_deviation_deg": dev_deg,
                "has_tool": has_tool,
                "geometric_metrics": geo_metrics_dict,
                "state": state.value,
                "verdict": verdict.value,
                "message": msg,
                "slot_crop_image": crop_b64
            })

        # 6. Đánh giá 3 Tiêu Chí Vàng
        detected_occupied = sum(1 for s in slot_details if s["state"] == SlotState.OCCUPIED.value)
        detected_vacant = sum(1 for s in slot_details if s["state"] == SlotState.VACANT.value)
        invalid_count = sum(1 for s in slot_details if s["verdict"] == SystemVerdict.FAIL.value)

        criterion_1 = all(s["state"] not in [SlotState.TILTED_MISALIGNED.value, SlotState.WRONG_SLOT_SIZE.value] for s in slot_details)
        criterion_2 = (detected_occupied + detected_vacant == slot_count)
        criterion_3 = all(s["state"] not in [SlotState.UNKNOWN_OBJECT.value, SlotState.WRONG_TRAY.value] for s in slot_details)

        overall_pass = (criterion_1 and criterion_2 and criterion_3 and invalid_count == 0)
        final_verdict = SystemVerdict.PASS if overall_pass else SystemVerdict.FAIL

        # Điều khiển Modbus: NGUYÊN TẮC: KHÔNG KHÓA CỬA VITME CHO CÁC LỖI QUẢN LÝ
        modbus_error = int(ModbusErrorCode.NORMAL_OK) if overall_pass else int(first_error_code)
        door_allowed = True  # Luôn cho phép đóng cửa vitme để không gây gián đoạn sản xuất, ghi nhận vào sổ cái để truy vết
        has_tilt_hazard = any(s.get("tilt_deviation_deg", 0) > 25.0 for s in slot_details)
        carousel_allowed = not has_tilt_hazard  # Chỉ khóa trục quay tủ nếu dụng cụ bị kênh xốp nguy cơ va quẹt

        # Cập nhật thanh ghi ảo
        self.modbus.write_audit_result(TrayAuditResult(
            tray_id=tray_id,
            frame_id=frame_id,
            verdict=final_verdict,
            criterion_1_position_ok=criterion_1,
            criterion_2_quantity_ok=criterion_2,
            criterion_3_identity_ok=criterion_3,
            nominal_capacity=slot_count,
            detected_occupied=detected_occupied,
            detected_vacant=detected_vacant,
            invalid_count=invalid_count,
            modbus_close_door_allowed=door_allowed,
            carousel_rotation_allowed=carousel_allowed,
            modbus_error_code=modbus_error
        ))

        elapsed_ms = round((time.perf_counter() - start_t) * 1000.0, 2)

        return {
            "stage_name": stage_name,
            "tray_id": tray_id,
            "slot_count": slot_count,
            "tray_verification": {
                "tray_id": tray_id,
                "tray_name": tray_row.get("tray_name", tray_id) if tray_row else tray_id,
                "frame_id": frame_id,
                "slot_count": slot_count,
                "corners": applied_corners,
                "corners_applied": applied_corners,
                "calibration_status": "CALIBRATED_EXACT" if is_calibrated else "DEFAULT_FALLBACK",
                "verdict": "PASS",
                "message": f"Hệ thống đã định vị và xác thực đúng Khay '{tray_row.get('tray_name', tray_id) if tray_row else tray_id}' (Khung {frame_id}, {slot_count} hốc) với ma trận 4 góc nắn phẳng phối cảnh."
            },
            "elapsed_ms": elapsed_ms,
            "images": {
                "step_a_raw_camera": self.encode_image_base64(annotated_raw),
                "step_b_rectified_2d": self.encode_image_base64(annotated_rectified),
                "step_c_neon_mask": self.encode_image_base64(neon_mask, format_ext=".png"),
                "step_d_tool_mask": self.encode_image_base64(tool_mask, format_ext=".png")
            },
            "slots": slot_details,
            "golden_invariants": {
                "criterion_1_position_ok": criterion_1,
                "criterion_2_quantity_ok": criterion_2,
                "criterion_3_identity_ok": criterion_3,
                "detected_occupied": detected_occupied,
                "detected_vacant": detected_vacant,
                "nominal_capacity": slot_count,
                "invalid_count": invalid_count,
                "final_verdict": final_verdict.value,
                "status_message": "Toàn bộ khay đạt chuẩn Poka-Yoke." if overall_pass else f"Vi phạm: {first_error_message}"
            },
            "modbus_signals": {
                "coil_00003_door_close_allowed": door_allowed,
                "coil_00004_carousel_rotation_allowed": carousel_allowed,
                "register_30001_shelf_level": 1,
                "register_30002_error_code": modbus_error,
                "alarm_text": "BÌNH THƯỜNG / PASS" if modbus_error == 0 else f"BÁO ĐỘNG LỖI MÃ #{modbus_error}"
            }
        }

    def execute_borrow_return_operation(
        self,
        user_id: str,
        user_name: str,
        action: str,  # "BORROW" hoặc "RETURN"
        tray_id: str,
        target_tool_uid: str,
        target_slot_index: int,
        img_check_1_bgr: np.ndarray,
        img_check_2_bgr: np.ndarray,
        corners: Optional[List[List[int]]] = None,
        slot_count: int = 6,
        assigned_slots: Optional[Dict[int, str]] = None,
        corners_1: Optional[List[List[int]]] = None,
        corners_2: Optional[List[List[int]]] = None,
        frame_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Bước 2: Vận hành kiểm định kép (Check 1 -> Check 2) và ghi nhận Sổ cái truy vết.
        """
        # Tự động truy xuất thông số chính xác của khay từ CSDL
        tray_meta = self.db.get_tray(tray_id)
        if tray_meta:
            if not frame_id:
                frame_id = tray_meta.get("frame_id", "FR_01")
            slot_count = tray_meta.get("slot_count", slot_count)
        elif not frame_id:
            frame_id = "FR_01"

        c1 = self.resolve_corners(tray_id=tray_id, custom_corners=corners_1)
        c2 = self.resolve_corners(tray_id=tray_id, custom_corners=corners_2)

        # Kiểm định ảnh lần 1
        res_1 = self.inspect_stage_step_by_step(
            img_bgr=img_check_1_bgr,
            tray_id=tray_id,
            corners=c1,
            slot_count=slot_count,
            assigned_slots=assigned_slots,
            stage_name="Lần 1 (Trước Thao Tác)"
        )

        # Kiểm định ảnh lần 2
        res_2 = self.inspect_stage_step_by_step(
            img_bgr=img_check_2_bgr,
            tray_id=tray_id,
            corners=c2,
            slot_count=slot_count,
            assigned_slots=assigned_slots,
            stage_name="Lần 2 (Sau Thao Tác)"
        )

        # Phân tích sự chuyển dịch trạng thái tại hốc mục tiêu (Hỗ trợ cả 1-index và 0-index)
        slot_idx_1based = target_slot_index if target_slot_index >= 1 else (target_slot_index + 1)
        target_slot_1 = next((s for s in res_1["slots"] if s["slot_index"] == slot_idx_1based), None)
        target_slot_2 = next((s for s in res_2["slots"] if s["slot_index"] == slot_idx_1based), None)

        state_1 = target_slot_1["state"] if target_slot_1 else "UNKNOWN"
        state_2 = target_slot_2["state"] if target_slot_2 else "UNKNOWN"

        # Kiểm tra dao cụ có đúng khay quy định hay không
        catalog = self.db.get_registered_catalog()
        tool_entry = catalog.get(target_tool_uid)
        assigned_tray = tool_entry.get("tray_id") if tool_entry else None
        tray_mismatch = (assigned_tray and assigned_tray != tray_id)

        # Phát hiện sự dịch chuyển trên các hốc khác
        other_shifts = []
        for s1, s2 in zip(res_1["slots"], res_2["slots"]):
            if s1["slot_index"] != slot_idx_1based and s1["state"] != s2["state"]:
                other_shifts.append(f"Hốc #{s1['slot_index']} ({s1['state']} -> {s2['state']})")

        transaction_valid = False
        audit_note = ""

        if tray_mismatch:
            transaction_valid = False
            audit_note = f"Vi phạm danh tính khay: Dao cụ {target_tool_uid} thuộc khay {assigned_tray}, không thuộc khay {tray_id} đang kiểm tra!"
        elif action.upper() == "BORROW":
            # Khi mượn: Lần 1 phải có mặt (OCCUPIED), Lần 2 phải được lấy ra (VACANT)
            if state_1 == SlotState.OCCUPIED.value and state_2 == SlotState.VACANT.value:
                transaction_valid = True
                audit_note = f"Mượn thành công {target_tool_uid}. Hốc #{slot_idx_1based} chuyển sang TRỐNG."
            elif state_1 == SlotState.VACANT.value:
                transaction_valid = False
                audit_note = f"Lỗi mượn: Dụng cụ tại hốc #{slot_idx_1based} vốn đã ở trạng thái TRỐNG từ trước!"
            elif state_2 == SlotState.OCCUPIED.value:
                transaction_valid = False
                audit_note = f"Lỗi mượn: Dụng cụ tại hốc #{slot_idx_1based} vẫn còn nguyên trong khay!"
            else:
                transaction_valid = False
                audit_note = f"Lỗi mượn: Trạng thái không hợp lệ ({state_1} -> {state_2})."

        elif action.upper() == "RETURN":
            # Khi trả: Lần 1 phải trống (VACANT), Lần 2 phải có mặt đúng vị trí (OCCUPIED)
            if state_1 == SlotState.VACANT.value and state_2 == SlotState.OCCUPIED.value:
                transaction_valid = True
                audit_note = f"Trả thành công {target_tool_uid}. Dụng cụ đã nằm lọt lòng khít rãnh."
            elif state_2 == SlotState.VACANT.value:
                transaction_valid = False
                audit_note = f"Lỗi trả: Chưa phát hiện dụng cụ được đặt vào hốc #{slot_idx_1based}!"
            elif state_2 in [SlotState.TILTED_MISALIGNED.value, SlotState.WRONG_SLOT_SIZE.value]:
                transaction_valid = False
                audit_note = f"Lỗi trả: Dụng cụ bị kênh xốp hoặc cắm sai cỡ ({target_slot_2['message']})!"
            elif state_2 in [SlotState.UNKNOWN_OBJECT.value, SlotState.WRONG_TRAY.value]:
                transaction_valid = False
                audit_note = f"Lỗi trả: Vật thể đưa vào không đúng danh tính ({target_slot_2['message']})!"
            else:
                transaction_valid = False
                audit_note = f"Lỗi trả: Chuyển dịch không hợp lệ ({state_1} -> {state_2})."

        if transaction_valid and other_shifts:
            transaction_valid = False
            audit_note = (
                f"CẢNH BÁO ANOMALOUS_MULTI_SHIFT: Giao dịch bị từ chối do phát hiện biến động trái phép ngoài hốc mục tiêu! "
                f"({', '.join(other_shifts)})"
            )
        elif not transaction_valid and other_shifts:
            audit_note += f" [Chú ý: Phát hiện biến động tại: {', '.join(other_shifts)}]"

        # Lưu ảnh bằng chứng và ghi vào CSDL SQLite nếu hợp lệ hoặc vi phạm
        timestamp_str = time.strftime("%Y%m%d_%H%M%S")
        photo_1_name = f"before_{user_id}_{target_tool_uid}_{timestamp_str}.jpg"
        photo_2_name = f"after_{user_id}_{target_tool_uid}_{timestamp_str}.jpg"
        p1_path = os.path.join(self.evidence_dir, photo_1_name)
        p2_path = os.path.join(self.evidence_dir, photo_2_name)
        cv2.imwrite(p1_path, img_check_1_bgr)
        cv2.imwrite(p2_path, img_check_2_bgr)

        # Ghi Sổ cái truy vết
        if transaction_valid:
            if action.upper() == "BORROW":
                self.db.record_borrow(
                    tool_uid=target_tool_uid,
                    user_id=user_id,
                    user_name=user_name,
                    frame_id=frame_id,
                    tray_id=tray_id,
                    slot_index=target_slot_index - 1,
                    photo_url=f"/data/evidence/{photo_1_name}"
                )
            else:
                self.db.record_return(
                    tool_uid=target_tool_uid,
                    user_id=user_id,
                    user_name=user_name,
                    frame_id=frame_id,
                    tray_id=tray_id,
                    slot_index=target_slot_index - 1,
                    ai_similarity_pct=round(target_slot_2["similarity_score"] * 100.0, 1) if target_slot_2 else 100.0,
                    is_damaged=False,
                    damage_desc="",
                    photo_url=f"/data/evidence/{photo_2_name}"
                )
        else:
            # Ghi nhận vi phạm quy chuẩn Poka-Yoke vào sổ cái truy vết
            self.db.record_violation(
                tool_uid=target_tool_uid,
                user_id=user_id,
                user_name=user_name,
                action=f"{action.upper()}_REJECTED",
                frame_id=frame_id,
                tray_id=tray_id,
                slot_index=target_slot_index - 1,
                reason=audit_note,
                before_photo_url=f"/data/evidence/{photo_1_name}",
                after_photo_url=f"/data/evidence/{photo_2_name}"
            )

        # NGUYÊN TẮC CỐT LÕI: KHÔNG KHÓA CỬA VITME, CHỈ LƯU DẤU HIỆU BẤT THƯỜNG ĐỂ TRUY VẾT
        final_door_allowed = True
        final_status_code = res_2["modbus_signals"]["register_30002_error_code"]
        if not transaction_valid and final_status_code == 0:
            final_status_code = int(ModbusErrorCode.UNKNOWN_OBJECT)

        has_tilt_hazard_2 = any(s.get("tilt_deviation_deg", 0) > 25.0 for s in res_2.get("slots", []))
        final_carousel_allowed = not has_tilt_hazard_2

        # Đồng bộ thanh ghi Modbus phần cứng / mô phỏng chuẩn xác theo kết quả giao dịch
        self.modbus.write_audit_result(TrayAuditResult(
            tray_id=tray_id,
            frame_id=frame_id,
            verdict=SystemVerdict.PASS if (transaction_valid and res_2["golden_invariants"]["final_verdict"] == "PASS") else SystemVerdict.FAIL,
            criterion_1_position_ok=res_2["golden_invariants"]["criterion_1_position_ok"],
            criterion_2_quantity_ok=bool(res_2["golden_invariants"]["criterion_2_quantity_ok"] and not other_shifts),
            criterion_3_identity_ok=res_2["golden_invariants"]["criterion_3_identity_ok"],
            nominal_capacity=slot_count,
            detected_occupied=res_2["golden_invariants"]["detected_occupied"],
            detected_vacant=res_2["golden_invariants"]["detected_vacant"],
            invalid_count=res_2["golden_invariants"]["invalid_count"] if transaction_valid else (res_2["golden_invariants"]["invalid_count"] + 1),
            modbus_close_door_allowed=final_door_allowed,
            carousel_rotation_allowed=final_carousel_allowed,
            modbus_error_code=final_status_code
        ))

        return {
            "transaction_id": f"TX_{timestamp_str}",
            "user": {
                "user_id": user_id,
                "user_name": user_name
            },
            "action": action.upper(),
            "tray_id": tray_id,
            "target_tool_uid": target_tool_uid,
            "target_slot_index": target_slot_index,
            "transaction_valid": transaction_valid,
            "audit_note": audit_note,
            "state_transition": {
                "before_state": state_1,
                "after_state": state_2
            },
            "check_1_result": res_1,
            "check_2_result": res_2,
            "modbus_interlock": {
                "door_close_allowed": final_door_allowed,
                "carousel_rotation_allowed": final_carousel_allowed,
                "status_code": final_status_code
            }
        }

