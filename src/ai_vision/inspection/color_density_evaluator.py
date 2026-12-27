"""Color Density and Morphology Evaluator (Cơ chế 1: Khay màu sắc & Hình học).

Thực hiện:
- Cổng 1: Đánh giá hốc trống (Dụng cụ đang mượn -> VACANT) dựa trên mặt nạ màu Neon và sự vắng mặt của vật thể kim loại.
- Cổng 3: Đánh giá Kích thước (đuôi rãnh hở <= 20%) và Vị trí (không kênh xốp, góc nghiêng <= 15°).
- Hoàn toàn loại bỏ FOD ngoài rãnh để triệt tiêu 100% báo động giả do giọt dầu mỡ / mạt kim loại.
"""

from typing import Tuple
import cv2
import numpy as np

from src.core.types import ColorDensityMetrics, SlotProfile


class ColorDensityEvaluator:
    """Đánh giá Mật độ màu khay để phán quyết Hốc trống, Kích thước và Vị trí."""

    def __init__(
        self,
        neon_hsv_lower: Tuple[int, int, int] = (70, 50, 40),
        neon_hsv_upper: Tuple[int, int, int] = (135, 255, 255),
    ):
        """Khởi tạo với dải màu xốp đáy Neon (Blue / Cyan)."""
        self.neon_lower = np.array(neon_hsv_lower, dtype=np.uint8)
        self.neon_upper = np.array(neon_hsv_upper, dtype=np.uint8)

    def extract_tray_color_mask(self, rectified_bgr: np.ndarray) -> np.ndarray:
        """Bóc tách mặt nạ màu phản quang đáy khay qua không gian màu HSV."""
        hsv = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.neon_lower, self.neon_upper)
        
        # Lọc nhẹ bằng Morphological Open để khử bụi nhỏ
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        return mask

    def extract_tool_material_mask(
        self, rectified_bgr: np.ndarray, neon_mask: np.ndarray
    ) -> np.ndarray:
        """
        Bóc tách mặt nạ vật liệu dụng cụ (Kim loại mạ Crom, thép, nhựa kỹ thuật, cao su).
        Loại trừ 100% màu khuôn đáy neon.
        """
        hsv = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2HSV)
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]
        gray = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2GRAY)

        # 1. Kim loại sáng bóng (Cờ lê, trục tua vít)
        metallic = ((sat < 50) & (val >= 115) & (neon_mask == 0)).astype(np.uint8) * 255

        # 2. Cán nhựa / cao su (màu đỏ, vàng, cam)
        red1 = cv2.inRange(hsv, np.array([0, 70, 50]), np.array([12, 255, 255]))
        red2 = cv2.inRange(hsv, np.array([168, 70, 50]), np.array([180, 255, 255]))
        yellow = cv2.inRange(hsv, np.array([18, 65, 70]), np.array([36, 255, 255]))
        plastic = cv2.bitwise_or(cv2.bitwise_or(red1, red2), yellow)

        # 3. Cạnh năng lượng Sobel cho cao su mờ đen
        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        grad = cv2.normalize(cv2.magnitude(gx, gy), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        edges = ((grad > 90) & (neon_mask == 0)).astype(np.uint8) * 255

        combined = cv2.bitwise_or(metallic, plastic)
        combined = cv2.bitwise_or(combined, edges)
        combined[neon_mask > 0] = 0

        # Làm sạch nhiễu hạt
        k = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        return cv2.morphologyEx(combined, cv2.MORPH_CLOSE, k)

    def evaluate_slot(
        self,
        rectified_bgr: np.ndarray,
        color_mask: np.ndarray,
        profile: SlotProfile,
    ) -> ColorDensityMetrics:
        """Đo lường chi tiết mật độ màu khay và góc nghiêng cho một hốc rãnh."""
        h, w = color_mask.shape[:2]
        
        # 1. Mặt nạ vùng rãnh
        slot_mask = np.zeros((h, w), dtype=np.uint8)
        poly = np.array(profile.polygon_coords, dtype=np.int32)
        cv2.fillPoly(slot_mask, [poly], 255)
        
        slot_area = int(np.count_nonzero(slot_mask))
        if slot_area == 0:
            return ColorDensityMetrics(
                exposed_ratio=1.0,
                is_empty=True,
                is_tilted=False,
                tail_exposed_ratio=1.0,
                size_matched=True,
            )

        # 2. Pixel màu đáy và pixel vật liệu trong rãnh
        exposed_pixels = np.bitwise_and(color_mask, slot_mask)
        exposed_count = int(np.count_nonzero(exposed_pixels))

        tool_mask = self.extract_tool_material_mask(rectified_bgr, color_mask)
        tool_in_slot = np.bitwise_and(tool_mask, slot_mask)

        # Tìm các khối vật thể liên thông có diện tích đáng kể
        cnts_tool, _ = cv2.findContours(tool_in_slot, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        large_tool_cnts = [c for c in cnts_tool if cv2.contourArea(c) > 3000]
        has_tool = (len(large_tool_cnts) > 0)

        # Ước lượng diện tích hốc rãnh danh định (~25% - 35% diện tích dải dọc)
        nominal_cavity = max(8000, int(slot_area * 0.28))
        cavity_exposure = round(min(1.0, float(exposed_count) / float(nominal_cavity)), 4)

        # CỔNG 1: Đánh giá Hốc trống (VACANT)
        # Hốc trống khi: Không có vật thể đáng kể trong rãnh
        if not has_tool:
            return ColorDensityMetrics(
                exposed_ratio=1.0,
                is_empty=True,
                is_tilted=False,
                tail_exposed_ratio=1.0,
                size_matched=True,
            )

        # CÓ VẬT TRONG RÃNH: Đo lường Kích thước & Vị trí
        x, y, bw, bh = cv2.boundingRect(poly)
        
        # 3. Đánh giá Kích thước: Cắt riêng 35% vùng đuôi hốc rãnh (tự thích ứng Hốc Dọc hoặc Hốc Ngang)
        tail_slot_mask = np.zeros_like(slot_mask)
        if bw > bh:
            # Hốc nằm ngang: Vùng đuôi nằm ở 35% bên phải của hốc
            tail_x_start = int(x + 0.65 * bw)
            tail_slot_mask[y : y + bh, tail_x_start : x + bw] = slot_mask[y : y + bh, tail_x_start : x + bw]
        else:
            # Hốc thẳng đứng: Vùng đuôi nằm ở 35% phía dưới của hốc
            tail_y_start = int(y + 0.65 * bh)
            tail_slot_mask[tail_y_start : y + bh, x : x + bw] = slot_mask[tail_y_start : y + bh, x : x + bw]

        tail_total_px = int(np.count_nonzero(tail_slot_mask))
        tail_exposed_px = int(np.count_nonzero(np.bitwise_and(color_mask, tail_slot_mask)))
        tail_exposed_ratio = round((tail_exposed_px / float(tail_total_px)) if tail_total_px > 0 else 0.0, 4)

        # Nếu hở màu đuôi > 20% (0.20) và có vật trong rãnh -> Cắm nhầm cỡ dao cụ!
        # (12cm vào 14cm hở ~27% - 35% ở đuôi)
        size_matched = bool(tail_exposed_ratio <= profile.max_tail_exposure)

        # 4. Đánh giá Vị trí: Kênh xốp / Đặt lệch gác chéo bờ xốp
        is_tilted = False
        if large_tool_cnts:
            c = max(large_tool_cnts, key=cv2.contourArea)
            _, _, angle = cv2.minAreaRect(c)
            # Rãnh thẳng đứng có góc minAreaRect là -90.0° hoặc 0.0°
            norm_angle = abs(angle)
            while norm_angle > 90.0:
                norm_angle -= 90.0
            deviation = min(abs(norm_angle - 0.0), abs(norm_angle - 90.0))
            if deviation > 15.0:
                is_tilted = True

        return ColorDensityMetrics(
            exposed_ratio=cavity_exposure,
            is_empty=False,
            is_tilted=is_tilted,
            tail_exposed_ratio=tail_exposed_ratio,
            size_matched=size_matched,
        )
