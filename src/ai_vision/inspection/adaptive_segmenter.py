"""Adaptive Contrast & Material Segmenter (Bộ Phân Đoạn Tự Thích Nghi).

Chịu trách nhiệm:
1. Phân đoạn đa vật liệu (Multi-material Tool Segmentation):
   - Nhận diện toàn diện: Thép mạ Crom, kim loại mờ, cán gỗ (búa), cán cao su đen, cán nhựa màu (đỏ/vàng/cam).
   - Miễn nhiễm với lóa sáng đèn LED (Specular Glare) và triệt tiêu bóng đổ (Cast Shadows).
2. Phát hiện hốc trống tự thích nghi (Adaptive Vacant Cavity Detection):
   - Đối với khay xốp 2 màu (đen/cyan, đen/vàng, đen/đỏ): Tự động đo diện tích lộ diện của hốc rãnh khoét âm.
   - Đối với khay kim loại nhôm: Dựa trên phân tích năng lượng cạnh và tỷ lệ tương phản hình thể.
"""

from typing import Dict, Optional, Tuple, Any
import cv2
import numpy as np


class AdaptiveSegmenter:
    """Bộ phân đoạn hình ảnh tự thích nghi cho môi trường công nghiệp Poka-Yoke."""

    def __init__(
        self,
        target_dimensions: Tuple[int, int] = (800, 400),
        border_margins: Tuple[int, int, int, int] = (30, 30, 20, 20) # Top, Bottom, Left, Right
    ):
        self.target_w, self.target_h = target_dimensions
        self.top_m, self.bottom_m, self.left_m, self.right_m = border_margins

    def extract_tray_cavity_mask(self, rectified_bgr: np.ndarray) -> np.ndarray:
        """
        Bóc tách mặt nạ hốc rãnh khoét đáy lộ ra (Relief Foam Cavity Mask).
        Tự động thích nghi với các màu xốp đáy: Cyan, Blue, Neon Yellow, Neon Green, Red.
        """
        if rectified_bgr is None or rectified_bgr.size == 0:
            return np.zeros((self.target_h, self.target_w), dtype=np.uint8)

        h, w = rectified_bgr.shape[:2]
        hsv = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2HSV)
        
        # 1. Dải màu Cyan / Blue (phổ biến nhất trong xốp 2 lớp shadow board)
        # Hue 75 - 135, Saturation >= 40 (hạ thấp để bắt cả vùng sáng lóa), Value >= 40
        cyan_mask = cv2.inRange(hsv, np.array([75, 40, 40]), np.array([135, 255, 255]))

        # 2. Dải màu Vàng / Cam Neon (Neon Yellow / Orange foam)
        yellow_mask = cv2.inRange(hsv, np.array([18, 70, 70]), np.array([38, 255, 255]))

        # 3. Dải màu Đỏ Neon
        red1 = cv2.inRange(hsv, np.array([0, 70, 70]), np.array([10, 255, 255]))
        red2 = cv2.inRange(hsv, np.array([170, 70, 70]), np.array([180, 255, 255]))
        red_mask = cv2.bitwise_or(red1, red2)

        combined_cavity = cv2.bitwise_or(cyan_mask, yellow_mask)
        combined_cavity = cv2.bitwise_or(combined_cavity, red_mask)

        # Khử viền mép ngoài của khay (Top, Bottom, Left, Right)
        combined_cavity[:self.top_m, :] = 0
        combined_cavity[h - self.bottom_m:, :] = 0
        combined_cavity[:, :self.left_m] = 0
        combined_cavity[:, w - self.right_m:] = 0

        # Lọc sạch nhiễu hạt bụi bằng Morphological Open & Close
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        clean_mask = cv2.morphologyEx(combined_cavity, cv2.MORPH_OPEN, kernel)
        clean_mask = cv2.morphologyEx(clean_mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))

        return clean_mask

    def extract_tool_foreground_mask(
        self,
        rectified_bgr: np.ndarray,
        cavity_mask: Optional[np.ndarray] = None
    ) -> np.ndarray:
        """
        Bóc tách mặt nạ toàn bộ thân dao cụ (Kim loại mạ Crom, Thép, Cán gỗ, Cán cao su, Cán nhựa).
        Triệt tiêu phông nền xốp đen và phông nhôm.
        """
        if rectified_bgr is None or rectified_bgr.size == 0:
            return np.zeros((self.target_h, self.target_w), dtype=np.uint8)

        h, w = rectified_bgr.shape[:2]
        gray = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2HSV)
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]

        if cavity_mask is None:
            cavity_mask = self.extract_tray_cavity_mask(rectified_bgr)

        # 1. Kim loại sáng bóng / Mạ Crom (Sat thấp, Val cao)
        # Loại trừ tuyệt đối vùng màu đáy cavity_mask
        metallic = ((sat < 65) & (val >= 110) & (cavity_mask == 0)).astype(np.uint8) * 255

        # 2. Cán gỗ (như búa thợ nguội: Hue 10..35, Sat 30..180, Val 60..240)
        wood = cv2.inRange(hsv, np.array([10, 30, 60]), np.array([38, 180, 240]))
        wood[cavity_mask > 0] = 0

        # 3. Cán nhựa kỹ thuật / Cao su màu (Đỏ, Vàng, Xanh lá)
        red1 = cv2.inRange(hsv, np.array([0, 70, 50]), np.array([12, 255, 255]))
        red2 = cv2.inRange(hsv, np.array([168, 70, 50]), np.array([180, 255, 255]))
        colored_plastic = cv2.bitwise_or(red1, red2)
        colored_plastic[cavity_mask > 0] = 0

        # 4. Thân cao su đen mờ / Thép tôi đen (Black oxide / Matt finish)
        # Nhận diện thông qua đường biên Gradient Sobel mạnh, kết hợp lấp đầy vùng kín
        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        mag = cv2.magnitude(gx, gy)
        grad_norm = cv2.normalize(mag, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        edges = ((grad_norm > 85) & (cavity_mask == 0)).astype(np.uint8) * 255

        # Hợp nhất các kênh vật liệu
        combined = cv2.bitwise_or(metallic, wood)
        combined = cv2.bitwise_or(combined, colored_plastic)
        combined = cv2.bitwise_or(combined, edges)

        # Loại bỏ 4 viền buồng tủ
        combined[:self.top_m, :] = 0
        combined[h - self.bottom_m:, :] = 0
        combined[:, :self.left_m] = 0
        combined[:, w - self.right_m:] = 0

        # Khử đáy rãnh màu một lần nữa
        combined[cavity_mask > 0] = 0

        # Lấp đầy các lỗ rỗng bên trong thân dao cụ (Morphological Close)
        k_close = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        closed = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, k_close)

        # Khử các mạt kim loại / hạt bụi nhỏ li ti (< 300 px)
        cnts, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        clean_mask = np.zeros_like(closed)
        for c in cnts:
            if cv2.contourArea(c) > 600:
                cv2.drawContours(clean_mask, [c], -1, 255, -1)

        # Đáy xốp màu cavity_mask TUYỆT ĐỐI không phải là thân dao cụ
        clean_mask[cavity_mask > 0] = 0

        # Triệt tiêu các viền ranh giới mảnh (1-2px) bằng Morphological Open
        clean_mask = cv2.morphologyEx(clean_mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))

        return clean_mask

    def analyze_slot(
        self,
        rectified_bgr: np.ndarray,
        x_start: int = 0,
        x_end: Optional[int] = None,
        y_start: int = 0,
        y_end: Optional[int] = None,
        cavity_mask: Optional[np.ndarray] = None,
        tool_mask: Optional[np.ndarray] = None,
        orientation: str = "vertical"
    ) -> Dict[str, Any]:
        """
        Phân tích chuyên sâu một hốc rãnh (tự thích ứng Hốc Dọc - mặc định, hoặc Hốc Ngang):
        Xác định chính xác trạng thái Trống hay Có Vật Thể, diện tích và contour thực thể.
        """
        h, w = rectified_bgr.shape[:2]
        x1 = max(0, x_start)
        x2 = min(w, x_end if x_end is not None else w)
        y1 = max(0, y_start)
        y2 = min(h, y_end if y_end is not None else h)

        resolved_orientation = (orientation or "vertical").lower()

        if cavity_mask is None:
            cavity_mask = self.extract_tray_cavity_mask(rectified_bgr)
        if tool_mask is None:
            tool_mask = self.extract_tool_foreground_mask(rectified_bgr, cavity_mask)

        slot_crop = rectified_bgr[y1:y2, x1:x2]
        sub_cavity = cavity_mask[y1:y2, x1:x2]
        sub_tool = tool_mask[y1:y2, x1:x2]

        crop_h, crop_w = slot_crop.shape[:2]
        slot_area = float(max(1, crop_h * crop_w))

        cavity_px = int(np.count_nonzero(sub_cavity))
        tool_px = int(np.count_nonzero(sub_tool))

        cavity_ratio = float(cavity_px) / slot_area
        tool_ratio = float(tool_px) / slot_area

        # Tìm các khối liên thông của vật thể trong hốc
        cnts_tool, _ = cv2.findContours(sub_tool, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if resolved_orientation == "horizontal":
            min_dim = crop_w * 0.25
            large_tool_cnts = [c for c in cnts_tool if cv2.contourArea(c) > 2000 and cv2.boundingRect(c)[2] > min_dim]
            # Vùng đuôi hốc rãnh ngang (35% phía bên phải)
            tail_x_start = int(crop_w * 0.65)
            tail_sub_cavity = sub_cavity[:, tail_x_start:]
        else:
            min_dim = crop_h * 0.25
            large_tool_cnts = [c for c in cnts_tool if cv2.contourArea(c) > 2000 and cv2.boundingRect(c)[3] > min_dim]
            # Vùng đuôi hốc rãnh dọc (35% phía dưới)
            tail_y_start = int(crop_h * 0.65)
            tail_sub_cavity = sub_cavity[tail_y_start:, :]

        tail_tot_px = tail_sub_cavity.size
        tail_cavity_ratio = float(np.count_nonzero(tail_sub_cavity)) / max(1.0, float(tail_tot_px))

        # Tiêu chí phán quyết Hốc Trống (VACANT) & Nhận diện Contour Dao Cụ:
        # 1. Nếu khay kim loại nhôm / xốp đơn sắc (không có màu đáy, cavity_px < 1,000 px):
        #    - Phân đoạn quang học dựa trên đường biên khép kín (Bilateral Gradient + Canny)
        #    - Nhận diện dao cụ khi tồn tại contour thon dài nằm lọt lòng trong hốc
        is_empty = False
        best_contour = None

        if cavity_px < 1000:
            gray_crop = cv2.cvtColor(slot_crop, cv2.COLOR_BGR2GRAY)
            filtered_crop = cv2.bilateralFilter(gray_crop, 7, 50, 50)
            edge_crop = cv2.Canny(filtered_crop, 40, 120)
            # Khử viền mép biên
            if crop_h > 40 and crop_w > 40:
                edge_crop[:15, :] = 0
                edge_crop[crop_h - 15:, :] = 0
                edge_crop[:, :15] = 0
                edge_crop[:, crop_w - 15:] = 0
            k_edge = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
            closed_edge = cv2.morphologyEx(edge_crop, cv2.MORPH_CLOSE, k_edge)
            cnts_edge, _ = cv2.findContours(closed_edge, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            isolated_tools = []
            for c in cnts_edge:
                bx, by, bw, bh = cv2.boundingRect(c)
                c_area = cv2.contourArea(c)
                if resolved_orientation == "horizontal":
                    if bw > (crop_w * 0.35) and bh > 15 and c_area > 2000:
                        ar = float(bw) / max(1.0, float(bh))
                        if ar >= 1.5:
                            isolated_tools.append(c)
                else:
                    if bh > (crop_h * 0.35) and bw > 15 and c_area > 2000:
                        ar = float(bh) / max(1.0, float(bw))
                        if ar >= 1.5:
                            isolated_tools.append(c)

            if len(isolated_tools) == 0:
                is_empty = True
            else:
                best_contour = max(isolated_tools, key=cv2.contourArea)
        elif cavity_px >= 7000 or cavity_ratio >= 0.18:
            is_empty = True
        else:
            # Khay xốp 2 màu nhưng có vật cắm lọt lòng che khuất đáy
            if len(large_tool_cnts) > 0:
                best_contour = max(large_tool_cnts, key=cv2.contourArea)
            elif tool_ratio < 0.08:
                is_empty = True

        return {
            "is_empty": is_empty,
            "cavity_px": cavity_px,
            "cavity_ratio": round(cavity_ratio, 4),
            "tool_px": tool_px,
            "tool_ratio": round(tool_ratio, 4),
            "tail_cavity_ratio": round(tail_cavity_ratio, 4),
            "has_significant_tool": (best_contour is not None),
            "tool_contour": best_contour,
            "slot_crop": slot_crop,
            "sub_tool_mask": sub_tool
        }
