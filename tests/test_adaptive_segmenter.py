import pytest
import numpy as np
import cv2
from src.ai_vision.inspection.adaptive_segmenter import AdaptiveSegmenter


class TestAdaptiveSegmenter:
    """Kiểm thử bộ phân đoạn tự thích nghi cho cả khay xốp và khay kim loại."""

    @pytest.fixture
    def segmenter(self):
        return AdaptiveSegmenter(target_dimensions=(800, 400))

    def test_cyan_foam_cavity_mask_extraction(self, segmenter):
        """Khay xốp 2 lớp đáy Cyan: Bóc tách đúng vùng màu cyan lộ diện."""
        tray = np.zeros((400, 800, 3), dtype=np.uint8) # Xốp đen
        # Vẽ hốc rãnh lộ màu Cyan (BGR: [220, 200, 0] ~ Cyan)
        # Trong HSV: Cyan có Hue ~ 90, Sat ~ 255, Val ~ 220
        cyan_bgr = np.uint8([[[230, 210, 20]]]) # BGR
        b, g, r = int(cyan_bgr[0,0,0]), int(cyan_bgr[0,0,1]), int(cyan_bgr[0,0,2])
        cv2.rectangle(tray, (100, 60), (180, 340), (b, g, r), -1)

        cavity_mask = segmenter.extract_tray_cavity_mask(tray)
        assert np.count_nonzero(cavity_mask) > 15000

    def test_multi_material_wood_and_metal_extraction(self, segmenter):
        """Nhận diện cả kim loại mạ Crom và cán gỗ búa, loại bỏ xốp than đen."""
        tray = np.zeros((400, 800, 3), dtype=np.uint8) # Xốp than đen
        # 1. Đầu búa kim loại (xám sáng bóng: BGR [180, 180, 180])
        cv2.rectangle(tray, (330, 60), (470, 120), (180, 180, 180), -1)
        # 2. Cán gỗ búa (vàng nâu: BGR [60, 130, 190] -> HSV H ~ 25, S ~ 170, V ~ 190)
        cv2.rectangle(tray, (380, 120), (420, 340), (60, 130, 190), -1)

        tool_mask = segmenter.extract_tool_foreground_mask(tray)
        assert np.count_nonzero(tool_mask) > 10000

    def test_empty_slot_determination_on_monochrome_tray(self, segmenter):
        """Trên khay đơn sắc không có màu đáy: Hốc không có dao cụ phải được phán quyết là trống."""
        # Khay nhôm trơn có vân xước nhẹ (BGR ~ [180, 180, 180])
        tray = np.full((400, 800, 3), 180, dtype=np.uint8)
        # Thêm nhiễu nhẹ mô phỏng xước nhôm
        noise = np.random.randint(-10, 10, (400, 800, 3), dtype=np.int16)
        tray = np.clip(tray.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        # Hốc 1: Không có gì
        res_empty = segmenter.analyze_slot(tray, 50, 180)
        assert res_empty["is_empty"] is True
        assert res_empty["has_significant_tool"] is False
